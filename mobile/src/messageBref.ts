// Cycle de vie d'un message bref (toast), séparé du rendu pour être vérifié avec une horloge maîtrisée.
// Avec l'animation native, le rappel de fin arrive de façon différée : il peut suivre la pose d'un nouveau message.
// Seul le message qui s'efface a le droit de disparaître.
export type Scene<M> = {
  poser: (message: M | null) => void;
  entrer: () => void;
  sortir: (fini: (termine: boolean) => void) => void;
};

export function messageBref<M>(scene: Scene<M>) {
  let rang = 0;
  let minuteur: ReturnType<typeof setTimeout> | undefined;
  return {
    montrer(message: M, dureeMs: number) {
      const moi = ++rang;
      clearTimeout(minuteur);
      scene.poser(message);
      scene.entrer();
      minuteur = setTimeout(() => scene.sortir((termine) => { if (termine && moi === rang) scene.poser(null); }), dureeMs);
    },
    arreter() { rang += 1; clearTimeout(minuteur); },
  };
}
