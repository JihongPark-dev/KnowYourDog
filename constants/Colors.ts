const tintColorLight = '#C46A2B';
const tintColorDark = '#F0A35E';

export default {
  light: {
    text: '#1F1A17',
    muted: '#6B625C',
    background: '#FBF8F4',
    card: '#FFFFFF',
    border: '#E8E1D9',
    tint: tintColorLight,
    tabIconDefault: '#B3A9A0',
    tabIconSelected: tintColorLight,
    safe: '#2E7D4F',
    caution: '#B7791F',
    danger: '#C0392B',
  },
  dark: {
    text: '#F5EFE9',
    muted: '#A89F97',
    background: '#141210',
    card: '#1F1C19',
    border: '#332E2A',
    tint: tintColorDark,
    tabIconDefault: '#6B625C',
    tabIconSelected: tintColorDark,
    safe: '#5CC48A',
    caution: '#E0B25A',
    danger: '#F0786A',
  },
};

/** Donut-chart slice colors, ordered by rank. The last one is for "Other". */
export const ChartPalette = ['#C46A2B', '#3B7EA1', '#5E9E6E', '#9C6ADE', '#D4A72C', '#A8A29E'];
