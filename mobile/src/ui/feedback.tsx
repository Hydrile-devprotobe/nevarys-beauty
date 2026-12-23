// Retours à l'utilisateur : toasts, confirmations, états vide / erreur / chargement, bandeau hors connexion.
// Tout est annoncé aux lecteurs d'écran (live regions) ; les animations respectent « Réduire les animations ».
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { Animated, Modal, Pressable, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import type { QueryState } from '../state/query';
import { useOnline } from '../state/network';
import { Action, colors, courbes, fonts, Icon, motion, useReduceMotion, type SymbolName } from '../theme';
import { haptic } from '../haptics';
import { Spinner, T } from './kit';

// --- Toasts ---------------------------------------------------------------------------------------------------
type Toast = { id: number; text: string; kind: 'ok' | 'error' | 'info' };
const ToastContext = createContext<(text: string, kind?: Toast['kind']) => void>(() => undefined);
export const useToast = () => useContext(ToastContext);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<Toast | null>(null);
  const progress = useRef(new Animated.Value(0)).current;
  const reduce = useReduceMotion();
  const insets = useSafeAreaInsets();
  const compteur = useRef(0);
  const minuteur = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);

  const show = useCallback((text: string, kind: Toast['kind'] = 'ok') => {
    if (kind === 'ok') haptic.success(); else if (kind === 'error') haptic.error();
    clearTimeout(minuteur.current);
    setToast({ id: ++compteur.current, text, kind });
    progress.setValue(0);
    Animated.timing(progress, { toValue: 1, duration: reduce ? 0 : motion.menu, easing: courbes.enter, useNativeDriver: true }).start();
    minuteur.current = setTimeout(() => {
      Animated.timing(progress, { toValue: 0, duration: reduce ? 0 : motion.micro, easing: courbes.exit, useNativeDriver: true }).start(() => setToast(null));
    }, kind === 'error' ? 5000 : 3200);
  }, [progress, reduce]);
  useEffect(() => () => clearTimeout(minuteur.current), []);

  return <ToastContext.Provider value={show}>
    {children}
    {toast ? <Animated.View pointerEvents="none" style={[styles.toast, { bottom: 90 + insets.bottom, opacity: progress,
      transform: [{ translateY: progress.interpolate({ inputRange: [0, 1], outputRange: [16, 0] }) }] }]}>
      <Icon name={toast.kind === 'error' ? 'info' : 'check'} size={18} color={toast.kind === 'error' ? colors.error : colors.ok} />
      <Text accessibilityLiveRegion="polite" accessibilityRole="alert" style={styles.toastText} maxFontSizeMultiplier={1.4}>{toast.text}</Text>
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

export function ErrorState({ error, onRetry, text }: { error?: { offline?: boolean; message?: string } | null; onRetry?: () => void; text?: string }) {
  const offline = !!error?.offline;
  return <View style={styles.empty} accessibilityLiveRegion="polite">
    <View style={styles.emptyIcon}><Icon name={offline ? 'wifioff' : 'info'} size={30} color={colors.gold} /></View>
    <T v="h2" header style={{ textAlign: 'center' }}>{offline ? 'Vous êtes hors connexion' : 'Un souci est survenu'}</T>
    <T style={{ textAlign: 'center' }}>{text ?? (offline ? 'Vérifiez votre connexion puis réessayez. Vos données restent en sécurité.' : error?.message || 'Réessayez dans un instant.')}</T>
    {onRetry ? <View style={{ alignSelf: 'stretch', marginTop: 8 }}><Action quiet onPress={onRetry}>Réessayer</Action></View> : null}
  </View>;
}

/** Bandeau affiché quand l'affichage vient du cache (dernière réponse connue). */
export function StaleNotice({ stale }: { stale: boolean }) {
  if (!stale) return null;
  return <View style={styles.stale} accessibilityLiveRegion="polite"><Icon name="clock" size={16} color={colors.gold} />
    <T v="small" color={colors.muted} style={{ flex: 1 }}>Affichage des dernières données connues : la mise à jour n’a pas pu se faire.</T></View>;
}

export function OfflineBanner() {
  const online = useOnline();
  const insets = useSafeAreaInsets();
  if (online) return null;
  return <View style={[styles.offline, { paddingTop: 8 + insets.top * 0 }]} accessibilityLiveRegion="polite" accessibilityRole="alert">
    <Icon name="wifioff" size={16} color={colors.onGold} /><Text style={styles.offlineText} maxFontSizeMultiplier={1.4}>Hors connexion — les achats et paiements nécessitent Internet.</Text>
  </View>;
}

/** M003 : invitation non bloquante ; l'installation passe par le lien de distribution de recette (aucune boutique publiée). */
export function UpdateBanner({ version, onDismiss }: { version: string; onDismiss: () => void }) {
  return <View style={styles.update} accessibilityRole="summary" accessibilityLiveRegion="polite">
    <Icon name="info" size={16} color={colors.text} />
    <Text style={styles.updateText} maxFontSizeMultiplier={1.4}>Version {version} disponible — installez-la depuis le lien de distribution NÉVARYS.</Text>
    <Pressable onPress={onDismiss} accessibilityRole="button" accessibilityLabel="Masquer l'information de mise à jour" hitSlop={12} style={styles.updateClose}><Icon name="close" size={16} color={colors.text} /></Pressable>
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
    if (q.loading) return <>{skeleton ?? <Spinner />}</>;
    return <ErrorState error={q.error} onRetry={() => void q.refetch()} />;
  }
  const vide = empty?.(q.data);
  return <>
    <StaleNotice stale={q.stale} />
    {vide ? (typeof vide === 'boolean' ? null : vide) : children(q.data)}
  </>;
}

const styles = StyleSheet.create({
  toast: { position: 'absolute', left: 16, right: 16, alignSelf: 'center', maxWidth: 520, flexDirection: 'row', alignItems: 'center', gap: 10, backgroundColor: colors.surface3, borderRadius: 14, borderWidth: 1, borderColor: colors.borderStrong, paddingHorizontal: 16, paddingVertical: 14 },
  toastText: { flex: 1, color: colors.text, fontFamily: fonts.semibold, fontSize: 14, lineHeight: 20 },
  backdrop: { flex: 1, backgroundColor: 'rgba(8,4,12,0.72)', alignItems: 'center', justifyContent: 'center', padding: 24 },
  dialog: { width: '100%', maxWidth: 420, backgroundColor: colors.card, borderRadius: 20, borderWidth: 1, borderColor: colors.borderStrong, padding: 22, gap: 10 },
  empty: { alignItems: 'center', gap: 10, paddingVertical: 36, paddingHorizontal: 12 },
  emptyIcon: { width: 68, height: 68, borderRadius: 34, backgroundColor: colors.imperial, borderWidth: 1, borderColor: colors.border, alignItems: 'center', justifyContent: 'center', marginBottom: 6 },
  stale: { flexDirection: 'row', alignItems: 'center', gap: 8, backgroundColor: colors.imperial, borderRadius: 12, padding: 12, borderWidth: 1, borderColor: colors.border },
  offline: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8, backgroundColor: colors.gold, paddingHorizontal: 14, paddingBottom: 8 },
  offlineText: { color: colors.onGold, fontFamily: fonts.bold, fontSize: 12, flexShrink: 1 },
  update: { flexDirection: 'row', alignItems: 'center', gap: 8, backgroundColor: colors.surface3, paddingHorizontal: 14, paddingVertical: 8 },
  updateText: { color: colors.text, fontFamily: fonts.bold, fontSize: 12, flex: 1 },
  updateClose: { minWidth: 44, minHeight: 44, alignItems: 'center', justifyContent: 'center' },
});
