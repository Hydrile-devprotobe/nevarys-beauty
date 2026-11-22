const media = './assets/';
const isRelease = process.env.NEVARYS_RELEASE === '1';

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

const appId = process.env.EXPO_PUBLIC_APP_ID || 'com.nevarys.beauty.preview';

module.exports = {
  name: 'NÉVARYS BEAUTY',
  slug: 'nevarys-beauty',
  owner: process.env.EXPO_OWNER || undefined,
  version: '1.0.0',
  orientation: 'portrait',
  userInterfaceStyle: 'light',
  icon: `${media}app-icon.png`,
  ios: {
    bundleIdentifier: appId,
    supportsTablet: false,
    config: { usesNonExemptEncryption: false },
  },
  android: {
    package: appId,
    adaptiveIcon: {
      foregroundImage: `${media}android-foreground.png`,
      monochromeImage: `${media}android-monochrome.png`,
      backgroundColor: '#24072E',
    },
  },
  web: { bundler: 'metro', favicon: `${media}favicon.png` },
  plugins: [
    ['expo-splash-screen', {
      backgroundColor: '#24072E', image: `${media}splash.png`, imageWidth: 150,
    }],
    'expo-secure-store',
    'expo-web-browser',
  ],
  extra: { eas: process.env.EAS_PROJECT_ID ? { projectId: process.env.EAS_PROJECT_ID } : undefined },
};
