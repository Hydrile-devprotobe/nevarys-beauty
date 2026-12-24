// Justificatif PDF d'une commande payée : téléchargé avec le jeton du compte (jamais via une URL publique),
// enregistré dans le cache de l'application puis proposé au partage natif (enregistrer, envoyer, imprimer).
import { File, Paths } from 'expo-file-system';
import * as Sharing from 'expo-sharing';
import { Platform } from 'react-native';
import type { Api } from './client';
import { delais } from './delais';

export async function shareReceipt(api: Api, reference: string): Promise<'shared' | 'saved' | 'unavailable'> {
  const response = await api.receipt(reference);
  const bytes = new Uint8Array(await response.arrayBuffer());
  if (Platform.OS === 'web') {
    const url = URL.createObjectURL(new Blob([bytes as BlobPart], { type: 'application/pdf' }));
    const a = document.createElement('a');
    a.href = url; a.download = `justificatif-${reference}.pdf`; a.click();
    setTimeout(() => URL.revokeObjectURL(url), delais.liberation);
    return 'saved';
  }
  const file = new File(Paths.cache, `justificatif-${reference}.pdf`);
  if (file.exists) file.delete();
  file.create();
  file.write(bytes);
  if (!(await Sharing.isAvailableAsync())) return 'unavailable';
  await Sharing.shareAsync(file.uri, { mimeType: 'application/pdf', dialogTitle: `Justificatif ${reference}`, UTI: 'com.adobe.pdf' });
  return 'shared';
}
