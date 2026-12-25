// Retours à l'utilisateur : messages brefs, confirmations, états vide / erreur / chargement, mise à jour proposée.
// Tout est annoncé aux lecteurs d'écran (live regions) ; les animations respectent « Réduire les animations ».
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { Animated, Modal, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import type { QueryState } from '../state/query';
import { delais } from '../delais';
import { etatErreur } from '../errors';
import { messageBref } from '../messageBref';
import { useNav } from '../navigation/auth';
import { Action, colors, courbes, fonts, Icon, motion, rayons, tailles, useReduceMotion, type SymbolName } from '../theme';
import { haptic } from '../haptics';
import { BoutonIcone, Spinner, T } from './kit';

// --- Toasts ---------------------------------------------------------------------------------------------------
type Toast = { id: number; text: string; kind: 'ok' | 'error' | 'info' };
// Sous l'en-tête, jamais en bas : le total et l'action principale y sont, et doivent rester lisibles.
const SOUS_ENTETE = 64;
const ToastContext = createContext<(text: string, kind?: Toast['kind']) => void>(() => undefined);
export const useToast = () => useContext(ToastContext);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<Toast | null>(null);
  const progress = useRef(new Animated.Value(0)).current;
  const reduce = useReduceMotion();
  const insets = useSafeAreaInsets();
  const compteur = useRef(0);
  const reduit = useRef(reduce);
  reduit.current = reduce;
  const [message] = useState(() => messageBref<Toast>({
    poser: setToast,
    entrer: () => {
      progress.setValue(0);
      Animated.timing(progress, { toValue: 1, duration: reduit.current ? 0 : motion.menu, easing: courbes.enter, useNativeDriver: true }).start();
    },
    sortir: fini => Animated.timing(progress, { toValue: 0, duration: reduit.current ? 0 : motion.micro, easing: courbes.exit, useNativeDriver: true })
      .start(({ finished }) => fini(finished)),
  }));

  const show = useCallback((text: string, kind: Toast['kind'] = 'ok') => {
    if (kind === 'ok') haptic.success(); else if (kind === 'error') haptic.error();
    message.montrer({ id: ++compteur.current, text, kind }, kind === 'error' ? delais.messageErreur : delais.message);
  }, [message]);
  useEffect(() => () => message.arreter(), [message]);

  return <ToastContext.Provider value={show}>
    {children}
    {toast ? <Animated.View pointerEvents="none" style={[styles.toastZone, { top: SOUS_ENTETE + insets.top, opacity: progress,
      transform: [{ translateY: progress.interpolate({ inputRange: [0, 1], outputRange: [-16, 0] }) }] }]}>
      <View style={styles.toast}><Icon name={toast.kind === 'ok' ? 'check' : 'info'} size={18} color={{ ok: colors.ok, error: colors.error, info: colors.gold }[toast.kind]} />
      <Text accessibilityLiveRegion="polite" accessibilityRole="alert" style={styles.toastText} maxFontSizeMultiplier={1.4}>{toast.text}</Text></View>
    </Animated.View> : null}
  </ToastContext.Provider>;
}

// --- Confirmation ---------------------------------------------------------------------------------------------
type Ask = { title: string; message?: string; confirm?: string; cancel?: string; destructive?: boolean };
const ConfirmContext = createContext<(ask: Ask) => Promise<boolean>>(async () => false);
export const useConfirm = () => useContext(ConfirmContext);

export function ConfirmProvider({ children }: { children: ReactNode }) {
  const reduce = useReduceMotion();
  const [ask, setAsk] = useState<(Ask & { resolve: (ok: boolean) => void }) | null>(null);
  const confirm = useCallback((a: Ask) => new Promise<boolean>(resolve => setAsk({ ...a, resolve })), []);
  const fermer = (ok: boolean) => { ask?.resolve(ok); setAsk(null); };
  const valeur = useMemo(() => confirm, [confirm]);
  return <ConfirmContext.Provider value={valeur}>
    {children}
    <Modal visible={!!ask} transparent animationType={reduce ? 'none' : 'fade'} onRequestClose={() => fermer(false)} statusBarTranslucent>
      <View style={styles.backdrop}>
        <View style={styles.dialog} accessibilityViewIsModal>
          <T v="h2" header>{ask?.title ?? ''}</T>
          {ask?.message ? <T>{ask.message}</T> : null}
          <View style={{ gap: 10, marginTop: 8 }}>
            <Action onPress={() => fermer(true)}>{ask?.confirm ?? 'Confirmer'}</Action>
            <Action quiet onPress={() => fermer(false)}>{ask?.cancel ?? 'Annuler'}</Action>
          </View>
        </View>
      </View>
    </Modal>
  </ConfirmContext.Provider>;
}

// --- États ----------------------------------------------------------------------------------------------------
export function EmptyState({ icon = 'bag', title, text, action, onAction }: { icon?: SymbolName; title: string; text?: string; action?: string; onAction?: () => void }) {
  return <View style={styles.empty}>
    <View style={styles.emptyIcon}><Icon name={icon} size={30} color={colors.gold} /></View>
    <T v="h2" header style={{ textAlign: 'center' }}>{title}</T>
    {text ? <T style={{ textAlign: 'center' }}>{text}</T> : null}
    {action && onAction ? <View style={{ alignSelf: 'stretch', marginTop: 8 }}><Action onPress={onAction}>{action}</Action></View> : null}
  </View>;
}

export function ErrorState({ error, onRetry }: { error?: unknown; onRetry?: () => void }) {
  const nav = useNav();
  const e = etatErreur(error);
  return <View style={styles.empty} accessibilityLiveRegion="polite">
    <View style={styles.emptyIcon}><Icon name={e.icone} size={30} color={colors.gold} /></View>
    <T v="h2" header style={{ textAlign: 'center' }}>{e.titre}</T>
    <T style={{ textAlign: 'center' }}>{e.texte}</T>
    <View style={{ alignSelf: 'stretch', marginTop: 8 }}>
      {e.action === 'connexion' ? <Action onPress={() => nav.navigate('Login')}>Se connecter</Action>
        : e.action === 'reessayer' && onRetry ? <Action quiet onPress={onRetry}>Réessayer</Action>
        : <Action quiet onPress={() => nav.canGoBack() ? nav.goBack() : nav.navigate('Tabs')}>Revenir en arrière</Action>}
    </View>
  </View>;
}

/** Même information, sur une ligne : devis du sac, suite d'une liste… Le reste de l'écran reste utilisable. */
export function ErrorLine({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  const e = etatErreur(error);
  return <View style={styles.ligne} accessibilityRole="alert" accessibilityLiveRegion="polite">
    <Icon name={e.icone} size={20} color={colors.gold} />
    <View style={{ flex: 1, gap: 2 }}><T v="h3">{e.titre}</T><T v="small" color={colors.muted}>{e.texte}</T></View>
    {e.action === 'reessayer' ? <BoutonIcone icon="refresh" label="Réessayer" onPress={onRetry} color={colors.gold} /> : null}
  </View>;
}

/** Bandeau affiché quand l'affichage vient du cache (dernière réponse connue). */
export function StaleNotice({ stale }: { stale: boolean }) {
  if (!stale) return null;
  return <View style={styles.ligne} accessibilityLiveRegion="polite"><Icon name="clock" size={20} color={colors.gold} />
    <T v="small" color={colors.muted} style={{ flex: 1 }}>Dernières données connues : la mise à jour n’a pas pu se faire.</T></View>;
}

/** Mise à jour facultative (M003) : proposée sur l'accueil seulement ; aucune boutique publiée à ce jour. */
type Offre = { version: string; ignorer: () => void } | null;
const OffreContext = createContext<Offre>(null);
export const OffreProvider = OffreContext.Provider;
export function UpdateBanner() {
  const offre = useContext(OffreContext);
  if (!offre) return null;
  return <View style={styles.ligne} accessibilityLiveRegion="polite">
    <Icon name="download" size={20} color={colors.gold} />
    <T v="small" color={colors.text} style={{ flex: 1 }}>Version {offre.version} disponible : installez-la depuis le lien de distribution NÉVARYS.</T>
    <BoutonIcone icon="close" label="Masquer l’information de mise à jour" onPress={offre.ignorer} />
  </View>;
}

export function Skeleton({ height = 80, width = '100%', radius = 14 }: { height?: number; width?: number | `${number}%`; radius?: number }) {
  const reduce = useReduceMotion();
  const pulse = useRef(new Animated.Value(0.45)).current;
  useEffect(() => {
    if (reduce) { pulse.setValue(0.6); return; }
    const loop = Animated.loop(Animated.sequence([
      Animated.timing(pulse, { toValue: 0.9, duration: motion.editorial, easing: courbes.standard, useNativeDriver: true }),
      Animated.timing(pulse, { toValue: 0.45, duration: motion.editorial, easing: courbes.standard, useNativeDriver: true }),
    ]), { iterations: 4 }); // au plus 5 secondes : au-delà, l'attente reste indiquée sans mouvement
    loop.start();
    return () => loop.stop();
  }, [pulse, reduce]);
  return <Animated.View accessible={false} importantForAccessibility="no" style={{ height, width, borderRadius: radius, backgroundColor: colors.surface3, opacity: pulse }} />;
}

export function SkeletonList({ n = 4, height = 88 }: { n?: number; height?: number }) {
  return <View style={{ gap: 12 }} accessibilityLabel="Chargement" accessibilityLiveRegion="polite">{Array.from({ length: n }, (_, i) => <Skeleton key={i} height={height} />)}</View>;
}

/** Affiche chargement / erreur / vide / contenu pour une requête. */
export function Query<T>({ q, children, empty, skeleton }: {
  q: QueryState<T>; children: (data: T) => ReactNode; empty?: (data: T) => boolean | ReactNode; skeleton?: ReactNode;
}) {
  if (q.data === undefined) {
    if (q.loading || q.refreshing) return <>{skeleton ?? <Spinner />}</>;
    return <ErrorState error={q.error} onRetry={() => void q.refetch()} />;
  }
  const vide = empty?.(q.data);
  return <>
    <StaleNotice stale={q.stale} />
    {vide ? (typeof vide === 'boolean' ? null : vide) : children(q.data)}
  </>;
}

const styles = StyleSheet.create({
  toastZone: { position: 'absolute', left: 16, right: 16, alignItems: 'center' },
  toast: { width: '100%', maxWidth: 520, flexDirection: 'row', alignItems: 'center', gap: 10, backgroundColor: colors.surface3, borderRadius: rayons.l, borderWidth: 1, borderColor: colors.borderStrong, paddingHorizontal: 16, paddingVertical: 14 },
  toastText: { flex: 1, color: colors.text, fontFamily: fonts.semibold, fontSize: tailles.s, lineHeight: 20 },
  backdrop: { flex: 1, backgroundColor: colors.scrim, alignItems: 'center', justifyContent: 'center', padding: 24 },
  dialog: { width: '100%', maxWidth: 420, backgroundColor: colors.card, borderRadius: rayons.xl, borderWidth: 1, borderColor: colors.borderStrong, padding: 22, gap: 10 },
  empty: { alignItems: 'center', gap: 10, paddingVertical: 36, paddingHorizontal: 12 },
  emptyIcon: { width: 68, height: 68, borderRadius: 34, backgroundColor: colors.imperial, borderWidth: 1, borderColor: colors.borderStrong, alignItems: 'center', justifyContent: 'center', marginBottom: 6 },
  ligne: { flexDirection: 'row', alignItems: 'center', gap: 12, backgroundColor: colors.imperial, borderRadius: rayons.m, paddingLeft: 14, paddingRight: 6, paddingVertical: 8, minHeight: 60, borderWidth: 1, borderColor: colors.borderStrong },
});
