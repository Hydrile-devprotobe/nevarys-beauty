import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { randomUUID } from 'expo-crypto';
import { StatusBar } from 'expo-status-bar';
import * as WebBrowser from 'expo-web-browser';
import {
  ActivityIndicator, AppState, BackHandler, Image, Linking, Platform,
  Pressable, ScrollView, StyleSheet, Text, TextInput, View,
} from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import Svg, { Defs, LinearGradient, Rect, Stop } from 'react-native-svg';
import {
  CheckoutRejected, createCheckout, demo, loadCatalog, paymentUrl, phoneNumber, price,
  privacyUrl, refreshOrder, selectedLines, type Cart, type Catalog, type CheckoutInput,
  type Operator, type Order, type Product,
} from './commerce';
import { readCheckout, writeCheckout, type CheckoutRecord } from './checkoutStorage';
import { Action, colors, Icon, Notice, serif, type SymbolName } from './theme';

type Page = 'home' | 'catalog' | 'product' | 'bag' | 'checkout' | 'order';
type Form = CheckoutInput['customer'];
type StoredCart = { items: Cart; paidOrderId?: string };
const cartKey = `nevarys.${demo ? 'preview' : 'store'}.cart.v1`;
const tabItems: { page: Page; label: string; icon: SymbolName }[] = [
  { page: 'home', label: 'Accueil', icon: 'home' },
  { page: 'catalog', label: 'Boutique', icon: 'catalog' },
  { page: 'bag', label: 'Panier', icon: 'bag' },
  { page: 'order', label: 'Suivi', icon: 'receipt' },
];
const emptyForm = { name: '', phone: '', area: '', landmark: '', email: '' };
const formFields: { key: keyof Form; label: string; placeholder: string; optional?: boolean }[] = [
  { key: 'name', label: 'Nom complet', placeholder: 'Votre nom' },
  { key: 'phone', label: 'Téléphone de livraison', placeholder: '+237' },
  { key: 'area', label: 'Quartier', placeholder: 'Votre quartier' },
  { key: 'landmark', label: 'Repère', placeholder: 'Ex. près de la pharmacie', optional: true },
  { key: 'email', label: 'E-mail pour le reçu', placeholder: 'vous@exemple.com' },
];
const labels = {
  pending: 'Paiement en attente', paid: 'Paiement confirmé', failed: 'Paiement refusé',
  expired: 'Paiement expiré', review: 'Paiement en cours de vérification',
};
const shipmentLabels = { preparing: 'En préparation', shipped: 'Expédiée', delivered: 'Livrée' };

function SectionTitle({ title, children }: { title: string; children?: ReactNode }) {
  return <View style={styles.sectionTitle}><Text accessibilityRole="header" style={styles.heading}>{title}</Text>{children}</View>;
}

function ProductGrid({ products, open }: { products: Product[]; open: (p: Product) => void }) {
  return <View style={styles.grid}>{products.map(product => (
    <Pressable key={product.id} accessibilityRole="button" accessibilityLabel={`Voir ${product.name}`}
      onPress={() => open(product)} style={({ pressed }) => [styles.card, pressed && styles.pressed]}>
      <View style={styles.cardPhoto}><Image source={product.image} style={styles.fillPhoto} resizeMode="cover" /></View>
      <Text style={styles.cardCategory}>{product.category}</Text>
      <Text style={styles.cardTitle}>{product.name}</Text>
      <Text style={styles.cardAmount}>{product.variants.length > 1 ? 'Dès ' : ''}{price(Math.min(...product.variants.map(v => v.amount)))}</Text>
    </Pressable>
  ))}</View>;
}

function Empty({ icon, title, text, children }: { icon: SymbolName; title: string; text: string; children: ReactNode }) {
  return <View style={styles.empty}>
    <View style={styles.emptyIcon}><Icon name={icon} size={30} /></View>
    <Text style={styles.heading}>{title}</Text><Text style={styles.body}>{text}</Text>{children}
  </View>;
}

function Shop() {
  const [page, setPage] = useState<Page>('home');
  const [detailsBack, setDetailsBack] = useState<Page>('home');
  const [catalog, setCatalog] = useState<Catalog>();
  const [catalogError, setCatalogError] = useState(false);
  const [category, setCategory] = useState('Tout');
  const [search, setSearch] = useState('');
  const [productId, setProductId] = useState('');
  const [sku, setSku] = useState('');
  const [storedCart, setStoredCart] = useState<StoredCart>({ items: {} });
  const cart = storedCart.items;
  const [ready, setReady] = useState(false);
  const [form, setForm] = useState<Form>(emptyForm);
  const [zoneId, setZoneId] = useState('');
  const [operator, setOperator] = useState<Operator>('mtn');
  const [order, setOrder] = useState<Order>();
  const [attempt, setAttempt] = useState<Extract<CheckoutRecord, { input: CheckoutInput }>>();
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const locked = useRef(false);
  const orderRef = useRef<Order | undefined>(undefined);
  orderRef.current = order;

  const openCatalog = useCallback(async () => {
    setCatalogError(false);
    try { setCatalog(await loadCatalog()); }
    catch { setCatalogError(true); }
  }, []);

  useEffect(() => { void openCatalog(); }, [openCatalog]);
  useEffect(() => {
    let mounted = true;
    void Promise.all([AsyncStorage.getItem(cartKey), demo || Platform.OS !== 'web' ? readCheckout() : Promise.resolve(undefined)])
      .then(([cachedCart, record]) => {
        if (!mounted) return;
        const restored: StoredCart = cachedCart ? JSON.parse(cachedCart) : { items: {} };
        if (record && 'order' in record) {
          setOrder(record.order);
          if (record.order.status === 'paid' && restored.paidOrderId !== record.order.id) {
            restored.items = {};
            restored.paidOrderId = record.order.id;
          }
          if (record.order.status === 'pending' || record.order.status === 'review') setPage('order');
        }
        if (record && 'input' in record) { setAttempt(record); setPage('order'); }
        setStoredCart(restored);
        setReady(true);
      }).catch(() => { if (mounted) setNotice('Le panier local est indisponible. Fermez puis rouvrez l’application.'); });
    return () => { mounted = false; };
  }, []);
  useEffect(() => {
    if (ready) void AsyncStorage.setItem(cartKey, JSON.stringify(storedCart)).catch(() => setNotice('Impossible de sauvegarder le panier sur cet appareil.'));
  }, [storedCart, ready]);

  const saveOrder = useCallback(async (next: Order) => {
    await writeCheckout({ order: next });
    setOrder(next);
    setAttempt(undefined);
    if (next.status === 'paid') setStoredCart(current => current.paidOrderId === next.id ? current : { items: {}, paidOrderId: next.id });
    orderRef.current = next;
  }, []);

  const refresh = useCallback(async () => {
    const current = orderRef.current;
    if (demo || locked.current || !current) return;
    locked.current = true;
    setBusy(true);
    setNotice('');
    try { await saveOrder(await refreshOrder(current)); }
    catch { setNotice('Impossible de vérifier le statut. Réessayez dans quelques instants.'); }
    finally { locked.current = false; setBusy(false); }
  }, [saveOrder]);

  useEffect(() => {
    const subscription = AppState.addEventListener('change', state => {
      if (state === 'active' && ['pending', 'review'].includes(orderRef.current?.status ?? '')) void refresh();
    });
    return () => subscription.remove();
  }, [refresh]);

  function go(next: Page) { setNotice(''); setPage(next); }

  useEffect(() => {
    const back = BackHandler.addEventListener('hardwareBackPress', () => {
      const previous: Partial<Record<Page, Page>> = { product: detailsBack, checkout: 'bag', order: 'home', bag: 'home', catalog: 'home' };
      const next = previous[page];
      if (!next) return false;
      setNotice('');
      setPage(next);
      return true;
    });
    return () => back.remove();
  }, [detailsBack, page]);

  const product = catalog?.products.find(item => item.id === productId);
  const variant = product?.variants.find(item => item.sku === sku);
  const lines = selectedLines(catalog, cart);
  const count = lines.reduce((total, line) => total + line.quantity, 0);
  const missingItems = Boolean(catalog && Object.keys(cart).some(key => !lines.some(line => line.variant.sku === key)));
  const subtotal = lines.reduce((total, line) => total + line.quantity * line.variant.amount, 0);
  const zone = catalog?.zones.find(item => item.id === zoneId);
  const cartBusy = Boolean(attempt || order?.status === 'pending' || order?.status === 'review');

  function openProduct(item: Product) {
    setProductId(item.id);
    setSku(item.variants.find(v => v.available)?.sku ?? item.variants[0].sku);
    setDetailsBack(page);
    go('product');
  }

  function changeQuantity(item: string, change: number) {
    if (!ready || cartBusy || locked.current) return;
    setStoredCart(current => {
      const next = { ...current.items };
      const quantity = Math.min(10, (next[item] ?? 0) + change);
      if (quantity > 0) next[item] = quantity;
      else delete next[item];
      return { ...current, items: next };
    });
  }

  async function resumePayment(order: Order) {
    const url = paymentUrl(order.paymentUrl);
    if (!url) { setNotice('Le lien de paiement est indisponible. Actualisez le statut de votre commande.'); return; }
    try { await WebBrowser.openBrowserAsync(url); }
    catch { setNotice('Impossible d’ouvrir la page de paiement. Réessayez depuis le suivi.'); return; }
    void refresh();
  }

  async function sendCheckout(record: Extract<CheckoutRecord, { input: CheckoutInput }>) {
    if (locked.current || !ready) return;
    locked.current = true;
    setBusy(true);
    setNotice('');
    let next: Order | undefined;
    try {
      await writeCheckout(record);
      setAttempt(record);
      setOrder(undefined);
      orderRef.current = undefined;
      const created = await createCheckout(record.input, record.key);
      await saveOrder(created);
      next = created;
      setPage('order');
    } catch (error) {
      if (error instanceof CheckoutRejected) {
        try {
          await writeCheckout();
          setAttempt(undefined);
          setOrder(undefined);
          go('bag');
          void openCatalog();
        } catch { /* Conserver la tentative si son effacement a échoué. */ }
        setNotice(error.message);
      } else {
        setNotice('Nous ne pouvons pas confirmer le démarrage du paiement. Vérifiez la tentative avant de réessayer.');
      }
    } finally { locked.current = false; setBusy(false); }
    if (next?.status === 'pending' && !demo) await resumePayment(next);
  }

  function startCheckout() {
    if (attempt) { void sendCheckout(attempt); return; }
    const name = form.name.trim();
    const phone = phoneNumber(form.phone);
    const area = form.area.trim();
    const email = form.email.trim();
    if (!zone || !name || !phone || !area || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      setNotice('Renseignez une ville, votre nom, un téléphone camerounais, votre quartier et un e-mail valide.');
      return;
    }
    if (!lines.length || missingItems || lines.some(line => !line.variant.available)) {
      setNotice('Vérifiez la disponibilité des articles dans votre panier.');
      return;
    }
    void sendCheckout({ key: randomUUID(), input: {
      country: 'CM', currency: 'XAF', operator, zoneId: zone.id, expectedAmount: subtotal + zone.fee,
      customer: { name, phone, area, email, landmark: form.landmark.trim() },
      lines: lines.map(({ variant, quantity }) => ({ sku: variant.sku, expectedUnitAmount: variant.amount, quantity })),
    } });
  }

  async function simulate(status: 'paid' | 'failed') {
    if (!demo || order?.status !== 'pending' || locked.current) return;
    locked.current = true;
    try { await saveOrder({ ...order, status, fulfillment: status === 'paid' ? 'preparing' : undefined }); }
    catch { setNotice('Impossible d’enregistrer le paiement simulé.'); }
    finally { locked.current = false; }
  }

  const products = catalog?.products ?? [];
  const categories = ['Tout', ...new Set(products.map(item => item.category))];
  const filtered = products.filter(item => (category === 'Tout' || item.category === category) &&
    `${item.name} ${item.category}`.toLocaleLowerCase('fr').includes(search.trim().toLocaleLowerCase('fr')));

  return <SafeAreaView style={styles.safe}>
    <StatusBar style="dark" />
    <View style={styles.shell}>
      <View style={styles.header}>
        {page === 'product' || page === 'checkout'
          ? <Pressable style={styles.headerButton} accessibilityLabel="Retour" accessibilityRole="button" onPress={() => go(page === 'product' ? detailsBack : 'bag')}><Icon name="back" /></Pressable>
          : <View style={styles.headerButton} />}
        <Pressable accessibilityRole="button" accessibilityLabel="Accueil NÉVARYS BEAUTY" onPress={() => go('home')}>
          <Image source={require('../assets/brand.png')} style={styles.brand} resizeMode="contain" />
        </Pressable>
        <Pressable style={styles.headerButton} accessibilityRole="button" accessibilityLabel={`Panier, ${count} articles`} onPress={() => go('bag')}>
          <Icon name="bag" />{count > 0 && <View style={styles.badge}><Text style={styles.badgeText}>{count}</Text></View>}
        </Pressable>
      </View>
      <ScrollView key={page} style={styles.scroll} contentContainerStyle={styles.scrollContent} keyboardShouldPersistTaps="handled">
        {!ready && <View style={styles.content}><ActivityIndicator color={colors.plum} /></View>}
        {demo && <Text style={styles.preview}>MODE DÉMONSTRATION</Text>}
        {!!notice && <View style={styles.content}><Notice>{notice}</Notice></View>}

        {page === 'home' && <>
          <View style={styles.hero}>
            <Image source={demo ? require('../assets/hero.jpg') : products[0]?.image} style={styles.fillPhoto} resizeMode="cover" />
            <View style={StyleSheet.absoluteFill} pointerEvents="none">
              <Svg width="100%" height="100%" preserveAspectRatio="none" viewBox="0 0 100 100">
                <Defs><LinearGradient id="hero-shade" x1="0%" y1="100%" x2="55%" y2="0%">
                  <Stop offset="0%" stopColor="#19071A" stopOpacity="0.98" /><Stop offset="64%" stopColor="#210A23" stopOpacity="0.37" /><Stop offset="100%" stopColor="#210A23" stopOpacity="0" />
                </LinearGradient></Defs><Rect width="100" height="100" fill="url(#hero-shade)" />
              </Svg>
            </View>
            <View style={styles.heroCopy}>
              <Text accessibilityRole="header" style={styles.heroTitle}>La beauté,{ '\n'}en signature.</Text>
              <Pressable style={styles.heroAction} onPress={() => go('catalog')} accessibilityRole="button">
                <Text style={styles.heroActionText}>Découvrir la boutique</Text><Icon name="arrow" size={18} />
              </Pressable>
            </View>
          </View>
          <View style={styles.content}>
            <SectionTitle title="La sélection"><Pressable accessibilityRole="button" onPress={() => go('catalog')}><Text style={styles.link}>Tout voir</Text></Pressable></SectionTitle>
            <ProductGrid products={products.slice(0, 4)} open={openProduct} />
            {catalogError && <Action quiet onPress={() => void openCatalog()}>Recharger le catalogue</Action>}
          </View>
        </>}

        {page === 'catalog' && <View style={styles.content}>
          <SectionTitle title="Boutique" />
          <View style={styles.search}><Icon name="search" size={20} />
            <TextInput accessibilityLabel="Rechercher un produit" style={styles.searchInput} value={search} onChangeText={setSearch}
              placeholder="Rechercher un produit" placeholderTextColor={colors.muted} returnKeyType="search" />
          </View>
          <View style={styles.chips}>{categories.map(item => <Pressable key={item} onPress={() => setCategory(item)}
            accessibilityRole="button" accessibilityState={{ selected: item === category }} style={[styles.chip, item === category && styles.selected]}>
            <Text style={[styles.chipText, item === category && styles.selectedText]}>{item}</Text></Pressable>)}</View>
          {filtered.length ? <ProductGrid products={filtered} open={openProduct} /> :
            catalogError ? <Action quiet onPress={() => void openCatalog()}>Recharger le catalogue</Action> :
              catalog ? <Notice>Aucun article ne correspond à votre recherche.</Notice> : <ActivityIndicator color={colors.plum} />}
        </View>}

        {page === 'product' && product && variant && <>
          <Image style={styles.detailPhoto} source={product.image} resizeMode="cover" />
          <View style={styles.content}>
            <Text style={styles.cardCategory}>{product.category}</Text><SectionTitle title={product.name} />
            <Text style={styles.amount}>{price(variant.amount)}</Text>
            <Text style={styles.body}>{product.description}</Text>
            <View style={styles.chips}>{product.variants.map(item => <Pressable key={item.sku} onPress={() => setSku(item.sku)}
              accessibilityRole="button" accessibilityState={{ selected: item.sku === sku }} style={[styles.chip, item.sku === sku && styles.selected]}>
              <Text style={[styles.chipText, item.sku === sku && styles.selectedText]}>{item.label}{item.available ? '' : ' · Indisponible'}</Text>
            </Pressable>)}</View>
            <Action disabled={!variant.available || !ready || cartBusy} onPress={() => { changeQuantity(variant.sku, 1); go('bag'); }}>
              {cartBusy ? 'Paiement en cours' : variant.available ? 'Ajouter au panier' : 'Indisponible'}
            </Action>
          </View>
        </>}

        {page === 'bag' && <View style={styles.content}>
          <SectionTitle title="Votre panier" />
          {!lines.length && !missingItems && <Empty icon="bag" title="Le panier est vide" text="Retrouvez les soins et parfums dans la boutique."><Action onPress={() => go('catalog')}>Parcourir la boutique</Action></Empty>}
          {lines.map(({ product, variant, quantity }) => <View key={variant.sku} style={styles.row}>
            <Image style={styles.thumb} source={product.image} />
            <View style={styles.rowContent}>
              <Text style={styles.cardTitle}>{product.name}</Text>
              <Text style={styles.body}>{variant.label} · {price(variant.amount)}</Text>
              {!variant.available && <Text style={styles.link}>Indisponible</Text>}
              <View style={styles.counter}>
                <Pressable style={styles.counterButton} disabled={cartBusy} accessibilityRole="button" accessibilityLabel={`Retirer une unité de ${product.name}`} onPress={() => changeQuantity(variant.sku, -1)}><Icon name="minus" size={17} /></Pressable>
                <Text style={styles.cardAmount}>{quantity}</Text>
                <Pressable style={styles.counterButton} disabled={cartBusy || !variant.available || quantity >= 10} accessibilityRole="button" accessibilityLabel={`Ajouter une unité de ${product.name}`} onPress={() => changeQuantity(variant.sku, 1)}><Icon name="plus" size={17} /></Pressable>
              </View>
            </View>
          </View>)}
          {missingItems && <><Notice>Des articles de votre panier ne sont plus au catalogue.</Notice><Action quiet disabled={cartBusy} onPress={() => setStoredCart(current => ({ ...current, items: Object.fromEntries(lines.map(line => [line.variant.sku, line.quantity])) }))}>Retirer les articles indisponibles</Action></>}
          {!!lines.length && <><View style={styles.total}><Text style={styles.body}>Sous-total</Text><Text style={styles.amount}>{price(subtotal)}</Text></View>
            <Text style={styles.body}>Les frais de livraison dépendent de la zone choisie.</Text>
            {cartBusy ? <Action onPress={() => go('order')}>Suivre le paiement</Action> :
              <Action disabled={!ready || missingItems || lines.some(line => !line.variant.available)} onPress={() => go('checkout')}>Continuer vers la livraison</Action>}</>}
        </View>}

        {page === 'checkout' && <View style={styles.content}>
          <SectionTitle title="Livraison et paiement" />
          <Text style={styles.formLabel}>Ville de livraison</Text>
          <View style={styles.chips}>{catalog?.zones.map(item => <Pressable key={item.id} accessibilityRole="button"
            accessibilityState={{ selected: item.id === zoneId }} onPress={() => setZoneId(item.id)} style={[styles.chip, item.id === zoneId && styles.selected]}>
            <Text style={[styles.chipText, item.id === zoneId && styles.selectedText]}>{item.label} · {price(item.fee)}</Text></Pressable>)}</View>
          {formFields.map(field => <View key={field.key} style={styles.field}>
            <Text style={styles.formLabel}>{field.label}{field.optional ? ' (facultatif)' : ''}</Text>
            <TextInput accessibilityLabel={field.label} style={styles.input} maxLength={field.key === 'phone' ? 21 : 96}
              value={form[field.key]} placeholder={field.placeholder} placeholderTextColor={colors.muted}
              keyboardType={field.key === 'phone' ? 'phone-pad' : field.key === 'email' ? 'email-address' : 'default'}
              autoCapitalize={field.key === 'email' ? 'none' : 'sentences'} editable={!busy}
              onChangeText={value => setForm(current => ({ ...current, [field.key]: value }))} />
          </View>)}
          <Text style={styles.formLabel}>Opérateur Mobile Money</Text>
          <View style={styles.chips}>{(['mtn', 'orange'] as const).map(id => <Pressable key={id} accessibilityRole="button"
            accessibilityState={{ selected: operator === id }} style={[styles.chip, operator === id && styles.selected]} onPress={() => setOperator(id)}>
            <Text style={[styles.chipText, operator === id && styles.selectedText]}>{id === 'mtn' ? 'MTN MoMo' : 'Orange Money'}</Text></Pressable>)}</View>
          {demo && <Notice>Utilisez des coordonnées fictives. Aucun montant ne sera débité.</Notice>}
          <View style={styles.total}><Text style={styles.body}>{zone ? 'Total livraison incluse' : 'Sous-total'}</Text><Text style={styles.amount}>{price(subtotal + (zone?.fee ?? 0))}</Text></View>
          <Action onPress={startCheckout} busy={busy} disabled={!ready || cartBusy || !zone}>{demo ? 'Simuler le paiement' : 'Payer par Mobile Money'}</Action>
        </View>}

        {page === 'order' && <View style={styles.content}>
          <SectionTitle title="Suivi de commande" />
          {attempt ? <>
            <Notice>Une tentative doit être vérifiée. Reprenez-la avec la même référence.</Notice>
            <Action busy={busy} onPress={() => void sendCheckout(attempt)}>Vérifier la tentative</Action>
          </> : order ? <>
            <View style={styles.orderCard}>
              <Icon name={order.status === 'paid' ? 'check' : 'receipt'} size={29} />
              <Text accessibilityRole="header" style={styles.cardTitle}>{labels[order.status]}</Text>
              <Text style={styles.body}>Commande {order.reference}</Text>
              <Text style={styles.amount}>{price(order.amount)}</Text>
              {order.fulfillment && <Text style={styles.body}>{shipmentLabels[order.fulfillment]}</Text>}
            </View>
            {order.status === 'pending' && (demo ? <>
              <Action onPress={() => void simulate('paid')}>Simuler la confirmation</Action>
              <Action quiet onPress={() => void simulate('failed')}>Simuler un refus</Action>
            </> : <Action disabled={!order.paymentUrl} onPress={() => void resumePayment(order)}>Ouvrir le paiement Mobile Money</Action>)}
            {!demo && <Action quiet busy={busy} onPress={() => void refresh()}>Actualiser le statut</Action>}
            {(order.status === 'failed' || order.status === 'expired') && <Action quiet onPress={() => go('bag')}>Revenir au panier</Action>}
          </> : <Empty icon="receipt" title="Aucune commande" text="Votre dernière commande apparaîtra ici."><Action onPress={() => go('catalog')}>Voir le catalogue</Action></Empty>}
        </View>}
        {privacyUrl?.startsWith('https://') && (page === 'home' || page === 'checkout') &&
          <Pressable accessibilityRole="link" style={styles.privacy} onPress={() => void Linking.openURL(privacyUrl).catch(() => setNotice('Impossible d’ouvrir la politique de confidentialité.'))}>
            <Text style={styles.link}>Politique de confidentialité</Text></Pressable>}
      </ScrollView>
      <View style={styles.tabs}>
        {tabItems.map(item => {
          const active = page === item.page || (page === 'product' && item.page === detailsBack) || (page === 'checkout' && item.page === 'bag');
          return <Pressable key={item.page} accessibilityRole="tab" accessibilityState={{ selected: active }}
            style={[styles.tab, active && styles.activeTab]} onPress={() => { go(item.page); if (item.page === 'order') void refresh(); }}>
            <Icon name={item.icon} size={21} color={active ? colors.plum : colors.muted} />
            <Text style={[styles.tabLabel, active && styles.activeLabel]}>{item.label}</Text>
          </Pressable>;
        })}
      </View>
    </View>
  </SafeAreaView>;
}

export default function App() {
  return <SafeAreaProvider><Shop /></SafeAreaProvider>;
}

const styles = StyleSheet.create({
  safe: { backgroundColor: colors.ivory, flex: 1 },
  shell: { width: '100%', maxWidth: 540, alignSelf: 'center', flex: 1, backgroundColor: colors.paper },
  header: { height: 64, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 12, borderBottomWidth: 1, borderColor: colors.border, backgroundColor: colors.ivory },
  headerButton: { width: 44, minHeight: 44, justifyContent: 'center', alignItems: 'center' },
  brand: { width: 178, height: 51 },
  badge: { position: 'absolute', top: 1, right: 0, backgroundColor: colors.purple, minWidth: 17, paddingHorizontal: 3, height: 17, borderRadius: 9, alignItems: 'center', justifyContent: 'center' },
  badgeText: { fontSize: 10, color: colors.ivory, fontWeight: '700' },
  scroll: { flex: 1 }, scrollContent: { paddingBottom: 21 },
  preview: { backgroundColor: '#F2E6EF', textAlign: 'center', paddingVertical: 7, color: colors.purple, fontSize: 10, fontWeight: '700', letterSpacing: 1.75 },
  hero: { minHeight: 332, marginHorizontal: 16, marginTop: 16, justifyContent: 'flex-end', backgroundColor: colors.plum, overflow: 'hidden', borderRadius: 5 },
  fillPhoto: { position: 'absolute', top: 0, left: 0, width: '100%', height: '100%' },
  heroCopy: { padding: 23, alignItems: 'flex-start', gap: 18 },
  heroTitle: { fontFamily: serif, fontSize: 39, lineHeight: 42, color: colors.ivory, letterSpacing: -0.9 },
  heroAction: { paddingHorizontal: 13, minHeight: 43, flexDirection: 'row', gap: 9, alignItems: 'center', borderRadius: 3, backgroundColor: colors.gold },
  heroActionText: { color: colors.plum, fontWeight: '700', fontSize: 12 },
  content: { paddingHorizontal: 20, paddingTop: 20, gap: 13 },
  sectionTitle: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 10 },
  heading: { fontFamily: serif, fontSize: 30, lineHeight: 35, letterSpacing: -0.5, color: colors.plum, flexShrink: 1 },
  link: { color: colors.purple, textDecorationLine: 'underline', fontWeight: '700', fontSize: 13, paddingVertical: 7 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', rowGap: 20 },
  card: { width: '48.3%', gap: 4 },
  cardPhoto: { width: '100%', aspectRatio: 0.89, backgroundColor: '#EFE1DF', borderRadius: 4, overflow: 'hidden' },
  cardCategory: { color: colors.purple, fontSize: 10, textTransform: 'uppercase', letterSpacing: 1.35, fontWeight: '700', marginTop: 5 },
  cardTitle: { fontFamily: serif, color: colors.plum, fontSize: 20, lineHeight: 24 },
  cardAmount: { color: colors.ink, fontWeight: '600', fontSize: 13, marginTop: 2 },
  amount: { color: colors.plum, fontSize: 19, fontWeight: '700' },
  body: { color: colors.muted, fontSize: 14, lineHeight: 21 },
  search: { flexDirection: 'row', alignItems: 'center', gap: 9, paddingHorizontal: 12, borderRadius: 5, borderWidth: 1, borderColor: colors.border },
  searchInput: { minHeight: 46, flex: 1, color: colors.ink, fontSize: 15 },
  input: { minHeight: 44, paddingHorizontal: 12, borderRadius: 5, borderWidth: 1, borderColor: colors.border, color: colors.ink, fontSize: 15 },
  field: { gap: 5 },
  formLabel: { color: colors.plum, fontWeight: '700', fontSize: 13 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  chip: { borderRadius: 4, borderWidth: 1, borderColor: colors.border, paddingHorizontal: 12, paddingVertical: 8, minHeight: 42, justifyContent: 'center' },
  chipText: { color: colors.purple, fontSize: 13, fontWeight: '600' },
  selected: { backgroundColor: colors.plum, borderColor: colors.plum },
  selectedText: { color: colors.ivory },
  pressed: { opacity: 0.75 },
  detailPhoto: { width: '100%', height: 285, backgroundColor: '#EFE1DF' },
  row: { flexDirection: 'row', borderBottomWidth: 1, borderColor: colors.border, paddingVertical: 10, gap: 12 },
  thumb: { width: 72, height: 82, borderRadius: 4, backgroundColor: '#EFE1DF' },
  rowContent: { flex: 1, gap: 2 },
  counter: { flexDirection: 'row', alignItems: 'center', alignSelf: 'flex-start', gap: 5 },
  counterButton: { width: 44, minHeight: 44, alignItems: 'center', justifyContent: 'center' },
  total: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', borderTopWidth: 1, borderColor: colors.border, gap: 8, paddingTop: 13 },
  empty: { alignItems: 'flex-start', gap: 13, paddingVertical: 22 },
  emptyIcon: { backgroundColor: '#F2E6EF', padding: 14, borderRadius: 30 },
  orderCard: { borderWidth: 1, borderColor: colors.border, backgroundColor: colors.ivory, borderRadius: 5, padding: 18, gap: 8 },
  tabs: { flexDirection: 'row', borderTopWidth: 1, borderColor: colors.border, backgroundColor: colors.ivory },
  tab: { flex: 1, minHeight: 58, gap: 4, justifyContent: 'center', alignItems: 'center', borderTopWidth: 2, borderTopColor: 'transparent' },
  activeTab: { borderTopColor: colors.purple },
  tabLabel: { color: colors.muted, fontSize: 11 },
  activeLabel: { color: colors.plum, fontWeight: '700' },
  privacy: { marginHorizontal: 20, marginTop: 18, alignSelf: 'flex-start' },
});
