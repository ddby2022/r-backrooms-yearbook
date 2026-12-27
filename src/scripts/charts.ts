import { use, init, type ECharts } from 'echarts/core';
import {
  BarChart,
  LineChart,
  ScatterChart,
  HeatmapChart,
  TreemapChart,
} from 'echarts/charts';
import {
  GridComponent,
  TooltipComponent,
  LegendComponent,
  VisualMapComponent,
  MarkLineComponent,
  AriaComponent,
} from 'echarts/components';
import { SVGRenderer } from 'echarts/renderers';

use([
  BarChart,
  LineChart,
  ScatterChart,
  HeatmapChart,
  TreemapChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  VisualMapComponent,
  MarkLineComponent,
  AriaComponent,
  SVGRenderer,
]);

const INK = '#171a15';
const MUTED = '#5f6258';
const PAPER = '#fbf9f3';
const FONT_SANS = '"Inter Variable", "PingFang SC", "Microsoft YaHei", sans-serif';
const FONT_MONO = '"JetBrains Mono Variable", monospace';

const DEFAULT_TOOLTIP = {
  trigger: 'axis',
  confine: true,
  backgroundColor: 'rgba(23, 26, 21, 0.95)',
  borderWidth: 0,
  padding: [10, 13],
  textStyle: {
    color: PAPER,
    fontFamily: FONT_SANS,
    fontSize: 11,
    lineHeight: 18,
  },
  extraCssText: 'border-radius: 10px; box-shadow: 0 14px 40px rgba(0,0,0,.18);',
};

export function initChart(el: HTMLElement) {
  const optionId = el.dataset.optionId;
  if (!optionId) return;
  const optionNode = document.getElementById(`${optionId}-option`) as HTMLScriptElement | null;
  const optionText = optionNode?.textContent;
  if (!optionText) return;
  let option: Record<string, any>;
  try {
    option = JSON.parse(optionText);
  } catch (error) {
    console.error(`Could not parse chart option ${optionId}`, error);
    return;
  }

  const tooltip = {
    ...DEFAULT_TOOLTIP,
    ...(option.tooltip || {}),
  };
  tooltip.textStyle = {
    ...DEFAULT_TOOLTIP.textStyle,
    ...((option.tooltip || {}).textStyle || {}),
  };

  const chart = init(el, undefined, {
    renderer: 'svg',
    devicePixelRatio: Math.min(window.devicePixelRatio || 1, 2),
  });

  chart.setOption(
    {
      color: ['#171a15', '#e8753b', '#7b8e3e', '#4b61c9', '#a45a7a', '#d2ac45', '#6c8d7f'],
      textStyle: {
        color: INK,
        fontFamily: FONT_SANS,
      },
      animationDuration: 820,
      animationDurationUpdate: 520,
      animationEasing: 'cubicOut',
      animationEasingUpdate: 'cubicInOut',
      itemStyle: {
        borderColor: PAPER,
      },
      ...option,
      tooltip,
      aria: {
        enabled: true,
        decal: { show: false },
        ...(option.aria || {}),
      },
    } as Record<string, any>,
    { notMerge: true },
  );

  const resize = () => {
    if (!el.isConnected) return;
    chart.resize();
  };
  let raf = 0;
  const scheduleResize = () => {
    cancelAnimationFrame(raf);
    raf = requestAnimationFrame(resize);
  };
  if ('ResizeObserver' in window) {
    const observer = new ResizeObserver(scheduleResize);
    observer.observe(el);
  } else {
    window.addEventListener('resize', scheduleResize);
  }
  document.fonts?.ready.then(resize).catch(() => undefined);

  el.addEventListener('chart:dispose', () => chart.dispose());
}

export type { ECharts };
