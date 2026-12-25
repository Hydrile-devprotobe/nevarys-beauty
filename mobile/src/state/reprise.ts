// Reprise après une coupure : prévient l'écran quand le réseau revient ou quand l'application repasse au premier plan.
import { useEffect, useRef } from 'react';
import { AppState } from 'react-native';
import { useOnline } from './network';

export function useReprise(relire: () => void) {
  const online = useOnline();
  const derniere = useRef(relire);
  derniere.current = relire;
  const avant = useRef(online);
  useEffect(() => {
    if (online && !avant.current) derniere.current();
    avant.current = online;
  }, [online]);
  useEffect(() => {
    let etat = AppState.currentState;
    const abonnement = AppState.addEventListener('change', suivant => {
      if (suivant === 'active' && etat !== 'active') derniere.current();
      etat = suivant;
    });
    return () => abonnement.remove();
  }, []);
}
