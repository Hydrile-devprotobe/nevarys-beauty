import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { randomUUID } from 'expo-crypto';
import { useFonts } from 'expo-font';
import * as SplashScreen from 'expo-splash-screen';
import { StatusBar } from 'expo-status-bar';
import * as WebBrowser from 'expo-web-browser';
import {
  ActivityIndicator, AppState, BackHandler, Image, Keyboard, Linking, Platform,
  Pressable, ScrollView, StyleSheet, Text, TextInput, useWindowDimensions, View,
} from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import Svg, { Defs, LinearGradient, Rect, Stop } from 'react-native-svg';
import {
  CheckoutRejected, createCheckout, deliverableZones, demo, loadCatalog, paymentUrl, phoneNumber, price,
  privacyUrl, refreshOrder, selectedLines, termsUrl, webRecette, type Cart, type Catalog, type CheckoutInput,
  type Operator, type Order, type Product,
} from './commerce';
import { readCheckout, writeCheckout, type CheckoutRecord } from './checkoutStorage';
import { miseEnPage, type MiseEnPage } from './layout';
import { Action, Appear, colors, fontFiles, fonts, Icon, motion, Notice, type SymbolName } from './theme';

void SplashScreen.preventAutoHideAsync().catch(() => undefined);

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
const statusHelp = {
  pending: 'Validez la demande sur votre téléphone. Vos articles restent réservés pendant la vérification.',
  paid: 'Le paiement a été vérifié par NÉVARYS. Un reçu est envoyé par e-mail.',
  failed: 'L’opérateur n’a pas validé le paiement. Vos articles ne sont plus réservés.',
  expired: 'Le délai de validation est dépassé. Aucun paiement n’a été confirmé.',
  review: 'Notre équipe vérifie ce paiement avec le prestataire. Ne refaites pas de paiement.',
};
const pollDelay = 10000;
const pollMax = 12;

function SectionTitle({ title, children }: { title: string; children?: ReactNode }) {
  // Titres déjà grands : agrandissement système plafonné à 1,6× pour éviter les débordements ; le texte courant n'est pas plafonné.
  return <View style={styles.sectionTitle}><Text accessibilityRole="header" maxFontSizeMultiplier={1.6} style={styles.heading}>{title}</Text>{children}</View>;
}

function ProductGrid({ products, open, mise }: { products: Product[]; open: (p: Product) => void; mise: MiseEnPage }) {
  return <View style={[styles.grid, { columnGap: mise.ecart }]}>{products.map(product => (
    <Pressable key={product.id} accessibilityRole="button" accessibilityLabel={`Voir ${product.name}`}
      onPress={() => open(product)} style={({ pressed }) => [styles.card, { width: mise.carte }, pressed && styles.pressed]}>
      <View style={styles.cardPhoto}><Image source={product.image} style={styles.fillPhoto} resizeMode="cover" />
        {product.demo && !demo && <Text style={styles.demoTag}>Démonstration</Text>}</View>
      <View style={styles.cardBody}>
        <Text style={styles.cardCategory}>{product.category}</Text>
        <Text style={styles.cardTitle}>{product.name}</Text>
        <Text style={styles.cardFormat}>{product.variants.length > 1 ? `${product.variants.length} formats` : product.variants[0]?.label}</Text>
        <Text style={styles.cardAmount}>{product.variants.length > 1 ? 'Dès ' : ''}{price(Math.min(...product.variants.map(v => v.amount)))}</Text>
      </View>
    </Pressable>
  ))}</View>;
}

function Empty({ icon, title, text, children }: { icon: SymbolName; title: string; text: string; children: ReactNode }) {
  return <View style={styles.empty}>
    <View style={styles.emptyIcon}><Icon name={icon} size={30} color={colors.gold} /></View>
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
  const [terms, setTerms] = useState(false);
  const [order, setOrder] = useState<Order>();
  const [attempt, setAttempt] = useState<Extract<CheckoutRecord, { input: CheckoutInput }>>();
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [restored, setRestored] = useState<CheckoutRecord>();
  const locked = useRef(false);
  const fenetre = useWindowDimensions();
  const mise = miseEnPage(fenetre.width, fenetre.height, fenetre.fontScale);
  const contenu = [styles.content, { paddingHorizontal: mise.gouttiere }];
  const etroit = [...contenu, { maxWidth: mise.formulaire, width: '100%' as const, alignSelf: 'center' as const }];
  const [clavier, setClavier] = useState(false);
  useEffect(() => {
    // Android (redimensionnement) : barre d'onglets masquée pendant la saisie pour laisser la place aux champs.
    const montre = Keyboard.addListener('keyboardDidShow', () => setClavier(true));
    const cache = Keyboard.addListener('keyboardDidHide', () => setClavier(false));
    return () => { montre.remove(); cache.remove(); };
  }, []);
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
    void Promise.all([AsyncStorage.getItem(cartKey), demo || webRecette || Platform.OS !== 'web' ? readCheckout() : Promise.resolve(undefined)])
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
        setRestored(record);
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

  const refresh = useCallback(async (silent = false) => {
    const current = orderRef.current;
    if (demo || locked.current || !current) return;
    locked.current = true;
    if (!silent) { setBusy(true); setNotice(''); }
    try { await saveOrder(await refreshOrder(current)); }
    catch (error) {
      if (!silent) setNotice(error instanceof Error && error.message.startsWith('Commande introuvable')
        ? error.message : 'Impossible de vérifier le statut. Réessayez dans quelques instants.');
    }
    finally { locked.current = false; setBusy(false); }
  }, [saveOrder]);

  // Redémarrage pendant un paiement : statut relu auprès du serveur, ou tentative
  // rejouée avec la même clé (le serveur renvoie la même commande, sans second paiement).
  useEffect(() => {
    if (!restored) return;
    setRestored(undefined);
    if ('input' in restored) void sendCheckout(restored, { reprise: true });
    else if (['pending', 'review'].includes(restored.order.status)) void refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [restored]);

  // Pendant l'attente, vérification périodique bornée (comme le suivi web).
  useEffect(() => {
    if (demo || page !== 'order' || order?.status !== 'pending') return;
    let tries = 0;
    const timer = setInterval(() => {
      tries += 1;
      if (tries > pollMax) { clearInterval(timer); return; }
      void refresh(true);
    }, pollDelay);
    return () => clearInterval(timer);
  }, [page, order?.status, refresh]);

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
  const zones = deliverableZones(catalog?.zones ?? [], lines.map(line => line.product));
  const zone = zones.find(item => item.id === zoneId);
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

  async function sendCheckout(record: Extract<CheckoutRecord, { input: CheckoutInput }>, options: { reprise?: boolean } = {}) {
    if (locked.current || (!ready && !options.reprise)) return;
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
      setTerms(false); // acceptation redemandée à chaque commande
      next = created;
      setPage('order');
    } catch (error) {
      if (error instanceof CheckoutRejected) {
        try {
          await writeCheckout();
          setAttempt(undefined);
          setOrder(undefined);
          // Prix ou stock changé : retour au panier avec le catalogue à jour ; coordonnées : correction sur place.
          if (error.kind === 'changed') { go('bag'); void openCatalog(); } else go('checkout');
        } catch { /* Conserver la tentative si son effacement a échoué. */ }
        setNotice(error.message);
      } else {
        setNotice('Nous ne pouvons pas confirmer le démarrage du paiement. Vérifiez la tentative avant de réessayer.');
        setPage('order'); // la tentative conservée se reprend depuis le suivi, avec la même clé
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
    if (!terms) { setNotice('Acceptez les conditions de vente et de retour pour continuer.'); return; }
    if (!lines.length || missingItems || lines.some(line => !line.variant.available)) {
      setNotice('Vérifiez la disponibilité des articles dans votre panier.');
      return;
    }
    void sendCheckout({ key: randomUUID(), input: {
      country: 'CM', currency: 'XAF', operator, acceptedTerms: true, zoneId: zone.id, expectedAmount: subtotal + zone.fee,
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
    <StatusBar style="light" />
    <View style={[styles.shell, { maxWidth: mise.coquille }]}>
      <View style={[styles.header, mise.compact && styles.headerCompact]}>
        {page === 'product' || page === 'checkout'
          ? <Pressable style={styles.headerButton} accessibilityLabel="Retour" accessibilityRole="button" onPress={() => go(page === 'product' ? detailsBack : 'bag')}><Icon name="back" color={colors.text} /></Pressable>
          : <View style={styles.headerButton} />}
        <Pressable accessibilityRole="button" accessibilityLabel="Accueil NÉVARYS BEAUTY" style={styles.linkTarget} onPress={() => go('home')}>
          <Image source={require('../assets/brand.png')} style={[styles.brand, mise.compact && styles.brandCompact]} resizeMode="contain" />
        </Pressable>
        <Pressable style={styles.headerButton} accessibilityRole="button" accessibilityLabel={`Panier, ${count} articles`} onPress={() => go('bag')}>
          <Icon name="bag" color={colors.gold} />{count > 0 && <View style={styles.badge}><Text style={styles.badgeText}>{count}</Text></View>}
        </Pressable>
      </View>
      <ScrollView key={page} style={styles.scroll} contentContainerStyle={styles.scrollContent} keyboardShouldPersistTaps="handled"
        automaticallyAdjustKeyboardInsets keyboardDismissMode="on-drag"><Appear duration={motion.nav}>
        {!ready && <View style={contenu}><ActivityIndicator color={colors.gold} /></View>}
        {demo && <Text style={styles.preview}>MODE DÉMONSTRATION</Text>}
        {!!notice && <View style={etroit}><Notice>{notice}</Notice></View>}

        {page === 'home' && <>
          <View style={[styles.hero, { minHeight: mise.ouverture, marginHorizontal: mise.gouttiere - 4 }]}>
            {/* Même ouverture que l'accueil web : campagne en cours ou collection mise en avant. */}
            <Image source={demo ? require('../assets/hero.jpg') : catalog?.featured?.image ?? require('../assets/brand.png')}
              style={catalog?.featured?.image || demo ? styles.fillPhoto : styles.heroBrand} resizeMode={catalog?.featured?.image || demo ? 'cover' : 'contain'} />
            <View style={StyleSheet.absoluteFill} pointerEvents="none">
              <Svg width="100%" height="100%" preserveAspectRatio="none" viewBox="0 0 100 100">
                <Defs><LinearGradient id="hero-shade" x1="0%" y1="100%" x2="55%" y2="0%">
                  <Stop offset="0%" stopColor="#120A18" stopOpacity="0.98" /><Stop offset="60%" stopColor="#230D30" stopOpacity="0.45" /><Stop offset="100%" stopColor="#230D30" stopOpacity="0" />
                </LinearGradient></Defs><Rect width="100" height="100" fill="url(#hero-shade)" />
              </Svg>
            </View>
            <Appear style={styles.heroCopy} duration={motion.editorial}>
              {!!catalog?.featured?.eyebrow && <Text style={styles.heroEyebrow}>{catalog.featured.eyebrow}</Text>}
              <Text accessibilityRole="header" maxFontSizeMultiplier={1.5} style={styles.heroTitle}>{catalog?.featured?.title || 'La beauté,\nen signature.'}</Text>
              <Pressable style={styles.heroAction} onPress={() => go('catalog')} accessibilityRole="button">
                <Text style={styles.heroActionText}>Découvrir la boutique</Text><Icon name="arrow" size={18} color={colors.onGold} />
              </Pressable>
            </Appear>
            {!demo && catalog?.featured?.demo && <Text style={styles.heroDemo}>Visuel de démonstration</Text>}
          </View>
          <View style={contenu}>
            <SectionTitle title="La sélection"><Pressable accessibilityRole="button" style={styles.linkTarget} onPress={() => go('catalog')}><Text style={styles.link}>Tout voir</Text></Pressable></SectionTitle>
            <ProductGrid products={products.slice(0, mise.colonnes * 2)} open={openProduct} mise={mise} />
            {catalogError && <Action quiet onPress={() => void openCatalog()}>Recharger le catalogue</Action>}
          </View>
        </>}

        {page === 'catalog' && <View style={contenu}>
          <SectionTitle title="Boutique" />
          <View style={styles.search}><Icon name="search" size={20} color={colors.muted} />
            <TextInput accessibilityLabel="Rechercher un produit" style={styles.searchInput} value={search} onChangeText={setSearch}
              placeholder="Rechercher un produit" placeholderTextColor={colors.mauve} returnKeyType="search" />
          </View>
          <View style={styles.chips}>{categories.map(item => <Pressable key={item} onPress={() => setCategory(item)}
            accessibilityRole="button" accessibilityState={{ selected: item === category }} style={[styles.chip, item === category && styles.selected]}>
            <Text style={[styles.chipText, item === category && styles.selectedText]}>{item}</Text></Pressable>)}</View>
          {filtered.length ? <ProductGrid products={filtered} open={openProduct} mise={mise} /> :
            catalogError ? <Action quiet onPress={() => void openCatalog()}>Recharger le catalogue</Action> :
              catalog ? <Notice>Aucun article ne correspond à votre recherche.</Notice> : <ActivityIndicator color={colors.gold} />}
        </View>}

        {page === 'product' && product && variant && <View style={mise.large ? [styles.detailWide, { paddingHorizontal: mise.gouttiere }] : undefined}>
          <Image style={[styles.detailPhoto, { height: mise.photo }, mise.large && styles.detailPhotoWide]} source={product.image} resizeMode="cover"
            accessibilityIgnoresInvertColors accessible accessibilityLabel={product.name} />
          <View style={mise.large ? [styles.content, styles.detailText] : contenu}>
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
        </View>}

        {page === 'bag' && <View style={etroit}>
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

        {page === 'checkout' && <View style={etroit}>
          <SectionTitle title="Livraison et paiement" />
          <Text style={styles.formLabel}>Ville de livraison</Text>
          <View style={styles.chips}>{zones.map(item => <Pressable key={item.id} accessibilityRole="button"
            accessibilityState={{ selected: item.id === zoneId }} onPress={() => { setZoneId(item.id); setForm(current => ({ ...current, area: '' })); }}
            style={[styles.chip, item.id === zoneId && styles.selected]}>
            <Text style={[styles.chipText, item.id === zoneId && styles.selectedText]}>{item.label} · {price(item.fee)}</Text></Pressable>)}</View>
          {!!catalog && zones.length < catalog.zones.length && <Notice>{zones.length
            ? 'Certains articles de votre panier ne sont livrables que dans les villes proposées.'
            : 'Aucune ville ne peut recevoir tout le panier. Retirez l’article concerné ou contactez-nous.'}</Notice>}
          {zone && <Text style={styles.body}>Livraison {zone.label} : {price(zone.fee)}{zone.delay ? `, délai ${zone.delay}` : ''}. Paiement à la commande, aucun paiement à la livraison.</Text>}
          {zone && zone.areas.length > 0 && <>
            <Text style={styles.formLabel}>Quartier desservi</Text>
            <View style={styles.chips}>{zone.areas.map(item => <Pressable key={item} accessibilityRole="button"
              accessibilityState={{ selected: form.area === item }} onPress={() => setForm(current => ({ ...current, area: item }))}
              style={[styles.chip, form.area === item && styles.selected]}>
              <Text style={[styles.chipText, form.area === item && styles.selectedText]}>{item}</Text></Pressable>)}</View>
            <Text style={styles.body}>Votre quartier n’apparaît pas ? Nous ne le livrons pas encore.</Text>
          </>}
          {formFields.filter(field => field.key !== 'area' || !zone?.areas.length).map(field => <View key={field.key} style={styles.field}>
            <Text style={styles.formLabel}>{field.label}{field.optional ? ' (facultatif)' : ''}</Text>
            <TextInput accessibilityLabel={field.label} style={styles.input} maxLength={field.key === 'phone' ? 21 : 96}
              value={form[field.key]} placeholder={field.placeholder} placeholderTextColor={colors.mauve}
              keyboardType={field.key === 'phone' ? 'phone-pad' : field.key === 'email' ? 'email-address' : 'default'}
              autoCapitalize={field.key === 'email' ? 'none' : 'sentences'} editable={!busy}
              onChangeText={value => setForm(current => ({ ...current, [field.key]: value }))} />
          </View>)}
          <Text style={styles.formLabel}>Opérateur Mobile Money</Text>
          <View style={styles.chips}>{(['mtn', 'orange'] as const).map(id => <Pressable key={id} accessibilityRole="button"
            accessibilityState={{ selected: operator === id }} style={[styles.chip, styles.operatorChip, operator === id && styles.selected, operator === id && { borderColor: id === 'mtn' ? colors.mtn : colors.orange }]} onPress={() => setOperator(id)}>
            <View style={[styles.operatorMark, { backgroundColor: id === 'mtn' ? colors.mtn : colors.orange }]}><Text style={styles.operatorMarkText}>{id === 'mtn' ? 'MTN' : 'OM'}</Text></View>
            <Text style={[styles.chipText, operator === id && styles.selectedText]}>{id === 'mtn' ? 'MTN MoMo' : 'Orange Money'}</Text></Pressable>)}</View>
          <View style={styles.secure}><Icon name="shield" size={18} color={colors.ok} /><Text style={[styles.body, styles.checkText]}>Validation sur votre téléphone. NÉVARYS ne demande jamais votre code secret.</Text></View>
          <Pressable accessibilityRole="checkbox" accessibilityState={{ checked: terms }} onPress={() => setTerms(value => !value)} style={styles.check}>
            <View style={[styles.box, terms && styles.boxOn]}>{terms && <Icon name="check" size={16} color={colors.onGold} />}</View>
            <Text style={[styles.body, styles.checkText]}>J’accepte les conditions de vente, de retour et de rétractation.</Text>
          </Pressable>
          {termsUrl && <Pressable accessibilityRole="link" style={styles.linkTarget} onPress={() => void Linking.openURL(termsUrl as string).catch(() => setNotice('Impossible d’ouvrir les conditions.'))}>
            <Text style={styles.link}>Lire les conditions</Text></Pressable>}
          {demo && <Notice>Utilisez des coordonnées fictives. Aucun montant ne sera débité.</Notice>}
          <View style={styles.total}><Text style={styles.body}>{zone ? 'Total livraison incluse' : 'Sous-total'}</Text><Text style={styles.amount}>{price(subtotal + (zone?.fee ?? 0))}</Text></View>
          <Action onPress={startCheckout} busy={busy} disabled={!ready || cartBusy || !zone || !terms}>{demo ? 'Simuler le paiement' : 'Payer par Mobile Money'}</Action>
        </View>}

        {page === 'order' && <View style={etroit}>
          <SectionTitle title="Suivi de commande" />
          {attempt ? <>
            <Notice>Une tentative doit être vérifiée. Reprenez-la avec la même référence.</Notice>
            <Action busy={busy} onPress={() => void sendCheckout(attempt)}>Vérifier la tentative</Action>
          </> : order ? <>
            <View style={styles.orderCard}>
              <Icon name={order.status === 'paid' ? 'check' : 'receipt'} size={29} color={order.status === 'paid' ? colors.ok : colors.gold} />
              <Text accessibilityRole="header" style={styles.cardTitle}>{labels[order.status]}</Text>
              <Text style={styles.body}>Commande {order.reference}</Text>
              <Text style={styles.amount}>{price(order.amount)}</Text>
              <Text style={styles.body}>{statusHelp[order.status]}</Text>
              {order.fulfillment && <Text style={styles.formLabel}>{shipmentLabels[order.fulfillment]}</Text>}
              {order.delivery && <Text style={styles.body}>
                Livraison {order.delivery.zone}, {order.delivery.area} · {price(order.delivery.fee)}{order.delivery.delay ? ` · ${order.delivery.delay}` : ''}
                {order.delivery.carrier ? `\nTransporteur : ${order.delivery.carrier}${order.delivery.trackingNumber ? ` · suivi ${order.delivery.trackingNumber}` : ''}` : ''}
              </Text>}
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
          <Pressable accessibilityRole="link" style={[styles.privacy, styles.linkTarget, { marginHorizontal: mise.gouttiere }]} onPress={() => void Linking.openURL(privacyUrl).catch(() => setNotice('Impossible d’ouvrir la politique de confidentialité.'))}>
            <Text style={styles.link}>Politique de confidentialité</Text></Pressable>}
      </Appear></ScrollView>
      {!(clavier && Platform.OS === 'android') && <View style={styles.tabs}>
        {tabItems.map(item => {
          const active = page === item.page || (page === 'product' && item.page === detailsBack) || (page === 'checkout' && item.page === 'bag');
          return <Pressable key={item.page} accessibilityRole="tab" accessibilityState={{ selected: active }}
            style={[styles.tab, mise.compact && styles.tabCompact, active && styles.activeTab]} onPress={() => { go(item.page); if (item.page === 'order') void refresh(); }}>
            <Icon name={item.icon} size={21} color={active ? colors.gold : colors.mauve} />
            <Text style={[styles.tabLabel, active && styles.activeLabel]}>{item.label}</Text>
          </Pressable>;
        })}
      </View>}
    </View>
  </SafeAreaView>;
}

export default function App() {
  // Polices de la charte chargées avant le premier rendu ; en cas d'échec, polices système (aucun blocage).
  const [chargees, erreur] = useFonts(fontFiles);
  const pret = chargees || !!erreur;
  useEffect(() => { if (pret) void SplashScreen.hideAsync().catch(() => undefined); }, [pret]);
  if (!pret) return null;
  return <SafeAreaProvider><Shop /></SafeAreaProvider>;
}

const styles = StyleSheet.create({
  safe: { backgroundColor: colors.nocturne, flex: 1 },
  shell: { width: '100%', alignSelf: 'center', flex: 1, backgroundColor: colors.surface },
  header: { minHeight: 64, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 12, borderBottomWidth: 1, borderColor: colors.border, backgroundColor: colors.nocturne },
  headerButton: { width: 44, minHeight: 44, justifyContent: 'center', alignItems: 'center' },
  brand: { width: 178, height: 51, maxWidth: '60%' },
  headerCompact: { minHeight: 48 },
  brandCompact: { width: 140, height: 40 },
  badge: { position: 'absolute', top: 1, right: 0, backgroundColor: '#C4008C', minWidth: 17, paddingHorizontal: 3, minHeight: 17, borderRadius: 9, alignItems: 'center', justifyContent: 'center' },
  badgeText: { fontSize: 10, color: '#FFFFFF', fontFamily: fonts.bold },
  scroll: { flex: 1 }, scrollContent: { paddingBottom: 21 },
  preview: { backgroundColor: colors.plum, textAlign: 'center', paddingVertical: 7, color: colors.gold, fontSize: 10, fontFamily: fonts.bold, letterSpacing: 1.75 },
  hero: { minHeight: 332, marginHorizontal: 16, marginTop: 16, justifyContent: 'flex-end', backgroundColor: colors.imperial, overflow: 'hidden', borderRadius: 24, borderWidth: 1, borderColor: colors.border },
  fillPhoto: { position: 'absolute', top: 0, left: 0, width: '100%', height: '100%' },
  heroCopy: { padding: 22, alignItems: 'flex-start', gap: 16 },
  heroBrand: { position: 'absolute', top: 40, alignSelf: 'center', width: 220, height: 64, opacity: 0.35 },
  heroEyebrow: { color: colors.gold, fontSize: 11, fontFamily: fonts.bold, letterSpacing: 1.6, textTransform: 'uppercase', backgroundColor: 'rgba(67,11,56,0.7)', borderWidth: 1, borderColor: colors.borderStrong, borderRadius: 999, paddingHorizontal: 12, paddingVertical: 5, overflow: 'hidden' },
  heroTitle: { fontFamily: fonts.titleBold, fontSize: 34, lineHeight: 40, color: colors.text, letterSpacing: -0.4 },
  heroAction: { paddingHorizontal: 18, minHeight: 48, flexDirection: 'row', gap: 9, alignItems: 'center', borderRadius: 12, backgroundColor: colors.gold },
  heroActionText: { color: colors.onGold, fontFamily: fonts.bold, fontSize: 14 },
  content: { paddingHorizontal: 20, paddingTop: 22, gap: 14 },
  sectionTitle: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 10, borderLeftWidth: 3, borderLeftColor: colors.gold, paddingLeft: 10 },
  heading: { fontFamily: fonts.title, fontSize: 26, lineHeight: 32, color: colors.text, flexShrink: 1 },
  link: { color: colors.goldLight, textDecorationLine: 'underline', fontFamily: fonts.bold, fontSize: 13, paddingVertical: 7 },
  linkTarget: { minHeight: 44, justifyContent: 'center' },
  grid: { flexDirection: 'row', flexWrap: 'wrap', rowGap: 14 },
  card: { backgroundColor: 'rgba(35,13,48,0.72)', borderRadius: 16, borderWidth: 1, borderColor: colors.border, overflow: 'hidden' },
  cardPhoto: { width: '100%', aspectRatio: 0.75, backgroundColor: colors.surface2, overflow: 'hidden' },
  cardBody: { padding: 12, gap: 3 },
  cardCategory: { color: colors.mauve, fontSize: 10, textTransform: 'uppercase', letterSpacing: 1.2, fontFamily: fonts.bold },
  cardTitle: { fontFamily: fonts.bold, color: colors.text, fontSize: 15, lineHeight: 20 },
  cardFormat: { fontFamily: fonts.body, color: colors.muted, fontSize: 12 },
  cardAmount: { color: colors.goldLight, fontFamily: fonts.extrabold, fontSize: 14, marginTop: 4, letterSpacing: 0.3 },
  amount: { color: colors.goldLight, fontSize: 20, fontFamily: fonts.extrabold },
  body: { color: colors.muted, fontFamily: fonts.body, fontSize: 14, lineHeight: 21 },
  search: { flexDirection: 'row', alignItems: 'center', gap: 9, paddingHorizontal: 14, borderRadius: 999, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceLow },
  searchInput: { minHeight: 46, flex: 1, color: colors.text, fontFamily: fonts.body, fontSize: 15 },
  input: { minHeight: 48, paddingHorizontal: 14, borderRadius: 12, borderWidth: 1, borderColor: colors.borderStrong, backgroundColor: 'rgba(18,10,24,0.8)', color: colors.text, fontFamily: fonts.body, fontSize: 15 },
  field: { gap: 6 },
  formLabel: { color: colors.text, fontFamily: fonts.bold, fontSize: 13 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  chip: { borderRadius: 12, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.card, paddingHorizontal: 14, paddingVertical: 8, minHeight: 48, justifyContent: 'center' },
  chipText: { color: colors.muted, fontFamily: fonts.semibold, fontSize: 13 },
  selected: { backgroundColor: colors.plum, borderColor: colors.gold },
  selectedText: { color: colors.goldLight },
  operatorChip: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  operatorMark: { minWidth: 40, height: 26, borderRadius: 4, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 5 },
  operatorMarkText: { color: '#1B1300', fontFamily: fonts.extrabold, fontSize: 10 },
  secure: { flexDirection: 'row', alignItems: 'flex-start', gap: 10, borderWidth: 1, borderColor: 'rgba(39,174,96,0.3)', backgroundColor: 'rgba(39,174,96,0.08)', borderRadius: 12, padding: 12 },
  pressed: { opacity: 0.85, transform: [{ scale: 0.98 }] },
  detailPhoto: { width: '100%', height: 285, backgroundColor: colors.surface2 },
  detailWide: { flexDirection: 'row', gap: 28, paddingTop: 20, alignItems: 'flex-start' },
  detailPhotoWide: { width: '45%', borderRadius: 24 },
  detailText: { flex: 1, paddingHorizontal: 0, paddingTop: 0 },
  row: { flexDirection: 'row', borderWidth: 1, borderColor: colors.border, backgroundColor: 'rgba(35,13,48,0.55)', borderRadius: 16, padding: 12, gap: 12 },
  thumb: { width: 72, height: 82, borderRadius: 10, backgroundColor: colors.surface2 },
  rowContent: { flex: 1, gap: 2 },
  counter: { flexDirection: 'row', alignItems: 'center', alignSelf: 'flex-start', gap: 5, borderWidth: 1, borderColor: colors.border, borderRadius: 999, backgroundColor: colors.surfaceLow, marginTop: 4 },
  counterButton: { width: 44, minHeight: 44, alignItems: 'center', justifyContent: 'center' },
  total: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', borderTopWidth: 1, borderColor: colors.borderStrong, gap: 8, paddingTop: 13 },
  empty: { alignItems: 'flex-start', gap: 13, paddingVertical: 22 },
  emptyIcon: { backgroundColor: colors.plum, borderWidth: 1, borderColor: colors.borderStrong, padding: 14, borderRadius: 30 },
  orderCard: { borderWidth: 1, borderColor: colors.borderStrong, backgroundColor: colors.imperial, borderRadius: 24, padding: 20, gap: 8 },
  tabs: { flexDirection: 'row', borderTopWidth: 1, borderColor: colors.border, backgroundColor: colors.nocturne },
  tabCompact: { minHeight: 48, flexDirection: 'row', gap: 8 },
  tab: { flex: 1, minHeight: 58, gap: 4, justifyContent: 'center', alignItems: 'center', borderTopWidth: 2, borderTopColor: 'transparent' },
  activeTab: { borderTopColor: colors.gold },
  tabLabel: { color: colors.mauve, fontFamily: fonts.semibold, fontSize: 11 },
  activeLabel: { color: colors.gold, fontFamily: fonts.bold },
  privacy: { marginHorizontal: 20, marginTop: 18, alignSelf: 'flex-start' },
  demoTag: { position: 'absolute', left: 6, bottom: 6, backgroundColor: 'rgba(18,10,24,0.85)', color: colors.text, fontSize: 10, fontFamily: fonts.bold, paddingHorizontal: 6, paddingVertical: 3, borderRadius: 3 },
  check: { flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 48 },
  box: { width: 24, height: 24, borderRadius: 6, borderWidth: 1.5, borderColor: colors.gold, alignItems: 'center', justifyContent: 'center' },
  boxOn: { backgroundColor: colors.gold },
  checkText: { flex: 1 },
  heroDemo: { position: 'absolute', right: 8, top: 8, backgroundColor: 'rgba(18,10,24,0.85)', color: colors.text, fontSize: 10, fontFamily: fonts.bold, paddingHorizontal: 6, paddingVertical: 3, borderRadius: 3 },
});
