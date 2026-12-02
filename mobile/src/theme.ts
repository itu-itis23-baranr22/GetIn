import { Platform } from 'react-native';

export const theme = {
  colors: {
    background: '#14181c',
    surface: '#1c2228',
    foreground: '#e8edf1',
    muted: '#a6b2be',
    border: '#2c353e',
    accent: '#ff6b4a',
  },
  spacing: { small: 8, medium: 16, large: 24, section: 40 },
  typography: {
    displayFamily: Platform.select({ ios: 'Georgia', android: 'serif' }),
    heading: 36,
    body: 17,
    label: 13,
  },
} as const;
