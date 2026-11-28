// Garde d'accès : une action réservée aux membres renvoie vers la connexion, puis revient à l'action demandée.
import { CommonActions, useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { useCallback } from 'react';
import { useSession } from '../state/session';
import type { Redirect, RootParams } from './types';

export function useRequireAuth() {
  const navigation = useNavigation<NativeStackNavigationProp<RootParams>>();
  const { status } = useSession();
  return useCallback((redirect: Redirect, reason?: string) => {
    if (status === 'member') return true;
    navigation.navigate('Login', { redirect, reason });
    return false;
  }, [navigation, status]);
}

export const useNav = () => useNavigation<NativeStackNavigationProp<RootParams>>();

const ECRANS_AUTH = ['Login', 'Register', 'Verify', 'Forgot', 'Reset'];

/** Fin d'un parcours d'authentification : retire tous les écrans de connexion de la pile puis rejoint la destination. */
export function useCompleteAuth() {
  const navigation = useNav();
  return useCallback((redirect: Redirect) => {
    navigation.dispatch(state => {
      const routes = state.routes.filter(r => !ECRANS_AUTH.includes(r.name));
      const base = routes.length ? routes : [{ name: 'Tabs' as const }];
      const suite = redirect ? [...base, { name: redirect.name as string, params: redirect.params }] : base;
      return CommonActions.reset({ ...state, routes: suite as never, index: suite.length - 1 });
    });
  }, [navigation]);
}
