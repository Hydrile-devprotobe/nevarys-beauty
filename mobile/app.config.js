const media = './assets/';
const isRelease = process.env.NEVARYS_RELEASE === '1';
// Profil EAS « recette » : API de recette (clés de test côté serveur), installable à côté de l'app de production.
const isRecette = process.env.NEVARYS_PROFILE === 'recette';

function officialUrl(value) {
  if (!value) return false;
  try {
    const url = new URL(value);
    return url.protocol === 'https:' && !url.username && !url.password &&
      url.hostname.includes('.') && !/(^|\.)example\.(com|net|org)$/i.test(url.hostname) &&
      !/\.(invalid|local|test|localhost)$/i.test(url.hostname);
  } catch {
    return false;
  }
}

if ((isRelease || isRecette) && process.env.EXPO_PUBLIC_RECETTE_WEB) {
  throw new Error('EXPO_PUBLIC_RECETTE_WEB est réservé aux tests automatisés dans un navigateur.');
}

if (isRecette && (!officialUrl(process.env.EXPO_PUBLIC_API_URL) || !process.env.EXPO_PUBLIC_PAYMENT_HOSTS?.trim())) {
  throw new Error('Recette NÉVARYS : renseignez EXPO_PUBLIC_API_URL (API HTTPS de recette) et EXPO_PUBLIC_PAYMENT_HOSTS.');
}

if (isRelease && (
  !officialUrl(process.env.EXPO_PUBLIC_API_URL) ||
  !officialUrl(process.env.EXPO_PUBLIC_PRIVACY_URL) ||
  !process.env.EXPO_PUBLIC_PAYMENT_HOSTS?.trim() ||
  !process.env.EXPO_PUBLIC_APP_ID?.trim() ||
  !process.env.EAS_PROJECT_ID?.trim() ||
  !process.env.EXPO_OWNER?.trim()
)) {
  throw new Error('Production NÉVARYS : configurez le projet Expo, l’identifiant, l’API, les hôtes de paiement et la politique de confidentialité.');
}

const baseId = process.env.EXPO_PUBLIC_APP_ID || (isRecette ? 'com.nevarys.beauty' : 'com.nevarys.beauty.preview');
const appId = isRecette ? `${baseId}.recette` : baseId;

// Hôte de la boutique (liens https ouverts dans l'application). Le schéma `nevarys://` fonctionne sans aucune association de domaine ;
// les liens universels exigent en plus la publication de assetlinks.json / apple-app-site-association sur le site (autorisation distincte).
const boutiqueHost = (() => { try { return new URL(process.env.EXPO_PUBLIC_API_URL || '').hostname; } catch { return ''; } })();

module.exports = {
  name: 'Névarys Beauty',
  slug: 'nevarys-beauty',
  scheme: 'nevarys',
  owner: process.env.EXPO_OWNER || undefined,
  version: '1.0.0',
  // Rotation libre : paysage, tablettes, pliables et multifenêtre (Android 16 ignore de toute façon
  // le verrouillage d'orientation sur les grands écrans). Mise en page : src/layout.ts.
  orientation: 'default',
  userInterfaceStyle: 'light',
  icon: `${media}app-icon.png`,
  ios: {
    bundleIdentifier: appId,
    supportsTablet: false,
    config: { usesNonExemptEncryption: false },
    associatedDomains: boutiqueHost && !boutiqueHost.endsWith('.localhost') ? [`applinks:${boutiqueHost}`] : undefined,
  },
  android: {
    package: appId,
    intentFilters: boutiqueHost && !boutiqueHost.endsWith('.localhost') ? [{
      action: 'VIEW', autoVerify: true,
      data: [{ scheme: 'https', host: boutiqueHost, pathPrefix: '/produit' }, { scheme: 'https', host: boutiqueHost, pathPrefix: '/collection' },
        { scheme: 'https', host: boutiqueHost, pathPrefix: '/box' }, { scheme: 'https', host: boutiqueHost, pathPrefix: '/coffrets' },
        { scheme: 'https', host: boutiqueHost, pathPrefix: '/parrainage' }],
      category: ['BROWSABLE', 'DEFAULT'],
    }] : undefined,
    // Builds Gradle de la CI : numéro croissant (run GitHub). EAS : version distante.
    versionCode: process.env.NEVARYS_VERSION_CODE ? Number(process.env.NEVARYS_VERSION_CODE) : undefined,
    adaptiveIcon: {
      foregroundImage: `${media}android-foreground.png`,
      monochromeImage: `${media}android-monochrome.png`,
      backgroundColor: '#120A18',
    },
  },
  web: { bundler: 'metro', favicon: `${media}favicon.png` },
  plugins: [
    ['expo-splash-screen', {
      backgroundColor: '#120A18', image: `${media}splash.png`, imageWidth: 150,
    }],
    'expo-secure-store',
    'expo-web-browser',
  ],
  extra: { eas: process.env.EAS_PROJECT_ID ? { projectId: process.env.EAS_PROJECT_ID } : undefined },
};
