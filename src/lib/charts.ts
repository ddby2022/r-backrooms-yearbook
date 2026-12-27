export const CHART_FONT =
  '"Inter Variable", "PingFang SC", "Microsoft YaHei", sans-serif';
export const MONO_FONT = '"JetBrains Mono Variable", monospace';

export const COLORS = {
  ink: '#171a15',
  muted: '#5f6258',
  light: '#6a6d61',
  line: 'rgba(23, 26, 21, 0.10)',
  acid: '#c9e445',
  acidDeep: '#8eaa18',
  orange: '#e8753b',
  green: '#165b3e',
  blue: '#4b61c9',
  yellow: '#d2ac45',
  plum: '#a45a7a',
  teal: '#6c8d7f',
};

export const PALETTE = [
  COLORS.ink,
  COLORS.orange,
  COLORS.green,
  COLORS.blue,
  COLORS.plum,
  COLORS.yellow,
  COLORS.teal,
];

export function grid(extra: Record<string, any> = {}) {
  return {
    left: 6,
    right: 14,
    top: 36,
    bottom: 6,
    containLabel: true,
    ...extra,
  };
}

export function categoryAxis(data: string[], extra: Record<string, any> = {}) {
  return {
    type: 'category',
    data,
    boundaryGap: true,
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: {
      color: COLORS.muted,
      fontFamily: MONO_FONT,
      fontSize: 9,
      margin: 12,
      hideOverlap: true,
    },
    ...extra,
  };
}

export function valueAxis(extra: Record<string, any> = {}) {
  return {
    type: 'value',
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: {
      color: COLORS.muted,
      fontFamily: MONO_FONT,
      fontSize: 9,
      margin: 12,
    },
    splitLine: {
      lineStyle: {
        color: COLORS.line,
        type: 'dashed',
      },
    },
    ...extra,
  };
}

export function legend(extra: Record<string, any> = {}) {
  return {
    top: 0,
    right: 0,
    itemWidth: 7,
    itemHeight: 7,
    itemGap: 14,
    icon: 'circle',
    textStyle: {
      color: COLORS.muted,
      fontFamily: CHART_FONT,
      fontSize: 10,
    },
    ...extra,
  };
}

export function tooltip(extra: Record<string, any> = {}) {
  return {
    trigger: 'axis',
    confine: true,
    ...extra,
  };
}

export function lineSeries(name: string, data: Array<number | null>, extra: Record<string, any> = {}) {
  return {
    name,
    type: 'line',
    data,
    smooth: false,
    showSymbol: false,
    symbol: 'circle',
    symbolSize: 5,
    lineStyle: { width: 1.8 },
    emphasis: {
      focus: 'series',
      lineStyle: { width: 2.4 },
    },
    ...extra,
  };
}

export function barSeries(name: string, data: Array<number | null>, extra: Record<string, any> = {}) {
  return {
    name,
    type: 'bar',
    data,
    barMaxWidth: 18,
    itemStyle: {
      borderRadius: [5, 5, 0, 0],
    },
    emphasis: {
      focus: 'series',
    },
    ...extra,
  };
}

export function areaStyle(color: string, opacity = 0.1) {
  return {
    color: {
      type: 'linear',
      x: 0,
      y: 0,
      x2: 0,
      y2: 1,
      colorStops: [
        { offset: 0, color: hexToRgba(color, opacity) },
        { offset: 1, color: hexToRgba(color, 0) },
      ],
    },
  };
}

export function hexToRgba(hex: string, alpha: number): string {
  const normalized = hex.replace('#', '');
  const value = normalized.length === 3
    ? normalized.split('').map((c) => c + c).join('')
    : normalized;
  const r = Number.parseInt(value.slice(0, 2), 16);
  const g = Number.parseInt(value.slice(2, 4), 16);
  const b = Number.parseInt(value.slice(4, 6), 16);
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}
