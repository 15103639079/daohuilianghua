/**
 * ECharts 专业 K 线图组件
 * - 蜡烛图 + 成交量
 * - 十字光标、缩放、拖拽
 * - 增量数据更新
 */
import React, { useRef, useEffect, useCallback, useMemo } from 'react';
import ReactECharts from 'echarts-for-react';
import * as echarts from 'echarts';

// OKX 毫秒时间戳转 ECharts 时间字符串
function tsToTime(ts) {
  const d = new Date(ts);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

export default function KlineChart({ data = [], latestPrice, onRefresh, height = 400 }) {
  const chartRef = useRef(null);

  // 将原始 K 线数据转为 ECharts 格式
  const chartData = useMemo(() => {
    if (!data || data.length === 0) return { dates: [], values: [], volumes: [], latestPrice: null };

    const dates = [];
    const values = [];  // [open, close, low, high]
    const volumes = []; // { value, itemStyle }

    for (const k of data) {
      const timeStr = typeof k.time === 'number' ? tsToTime(k.time) : String(k.time);
      dates.push(timeStr);
      values.push([k.open, k.close, k.low, k.high]);
      const isUp = k.close >= k.open;
      volumes.push({
        value: k.volume || 0,
        itemStyle: { color: isUp ? 'rgba(34,197,94,0.6)' : 'rgba(239,68,68,0.6)' },
      });
    }

    const latestPrice = data.length > 0 ? data[data.length - 1].close : null;

    return { dates, values, volumes, latestPrice };
  }, [data]);

  const option = useMemo(() => {
    const upColor = '#22c55e';
    const downColor = '#ef4444';
    const { dates, values, volumes } = chartData;
    // 优先使用外部传入的最新价格（实时变动），其次使用最后一根K线收盘价
    const realPrice = latestPrice != null ? latestPrice : (data.length > 0 ? data[data.length - 1].close : null);
    const lastOpen = data.length > 0 ? data[data.length - 1].open : realPrice;
    const isUp = realPrice != null && realPrice >= lastOpen;
    const markLineOption = realPrice ? {
      symbol: 'none',
      data: [{ yAxis: realPrice }],
      silent: false,
      label: {
        show: true,
        position: 'end',
        formatter: () => realPrice.toFixed(2),
        color: '#fff',
        backgroundColor: isUp ? upColor : downColor,
        padding: [3, 6],
        borderRadius: 2,
        fontSize: 10,
        fontFamily: 'monospace',
      },
      lineStyle: {
        type: 'dashed',
        width: 1,
        color: isUp ? upColor : downColor,
      },
    } : undefined;

    return {
      animation: false,
      backgroundColor: 'transparent',
      tooltip: {
        trigger: 'axis',
        axisPointer: {
          type: 'cross',
          crossStyle: { color: '#999' },
          lineStyle: { color: '#999', type: 'dashed' },
        },
        formatter: function (params) {
          if (!params || params.length === 0) return '';
          const date = params[0].axisValue;
          const candle = params.find(p => p.seriesName === 'K线');
          const vol = params.find(p => p.seriesName === '成交量');
          if (!candle) return date;
          const [, o, c, l, h] = candle.data;
          return (
            `${date}<br/>` +
            `开: ${o?.toFixed(2)}<br/>` +
            `收: ${c?.toFixed(2)}<br/>` +
            `低: ${l?.toFixed(2)}<br/>` +
            `高: ${h?.toFixed(2)}<br/>` +
            `量: ${vol ? vol.data?.value?.toFixed(4) : '--'}`
          );
        },
      },
      axisPointer: {
        link: [{ xAxisIndex: 'all' }],
        label: { backgroundColor: '#777' },
      },
      grid: [
        { left: 60, right: 70, top: 10, height: '55%' },
        { left: 60, right: 70, top: '72%', height: '20%' },
      ],
      xAxis: [
        {
          type: 'category',
          data: dates,
          gridIndex: 0,
          axisLine: { lineStyle: { color: '#888' } },
          axisLabel: { show: false },
          splitLine: { show: false },
          axisTick: { show: false },
        },
        {
          type: 'category',
          data: dates,
          gridIndex: 1,
          axisLine: { lineStyle: { color: '#888' } },
          axisLabel: { color: '#999', fontSize: 10, formatter: (v) => v?.split(' ')[1] || '' },
          splitLine: { show: false },
          axisTick: { show: false },
        },
      ],
      yAxis: [
        {
          type: 'value',
          gridIndex: 0,
          position: 'right',
          scale: true,
          axisLine: { lineStyle: { color: '#888' } },
          axisLabel: {
            color: '#999',
            fontSize: 10,
            fontFamily: 'monospace',
            formatter: (v) => v?.toFixed(2),
          },
          splitLine: { lineStyle: { color: '#333', type: 'dashed' } },
        },
        {
          type: 'value',
          gridIndex: 1,
          scale: true,
          axisLabel: { show: false },
          splitLine: { show: false },
        },
      ],
      dataZoom: [
        {
          type: 'inside',
          xAxisIndex: [0, 1],
          start: Math.max(0, 100 - (100 * 60 / Math.max(dates.length, 1))),
          end: 100,
          minValueSpan: 5,
        },
        {
          type: 'slider',
          xAxisIndex: [0, 1],
          bottom: 4,
          height: 16,
          borderColor: 'transparent',
          backgroundColor: 'rgba(255,255,255,0.05)',
          fillerColor: 'rgba(59,130,246,0.2)',
          handleStyle: { color: '#3b82f6' },
          textStyle: { color: '#999', fontSize: 10 },
        },
      ],
      series: [
        {
          name: 'K线',
          type: 'candlestick',
          data: values,
          xAxisIndex: 0,
          yAxisIndex: 0,
          itemStyle: {
            color: upColor,
            color0: downColor,
            borderColor: upColor,
            borderColor0: downColor,
          },
          markLine: markLineOption || {},
        },
        {
          name: '成交量',
          type: 'bar',
          data: volumes,
          xAxisIndex: 1,
          yAxisIndex: 1,
          barMaxWidth: 20,
        },
      ],
    };
  }, [chartData, latestPrice]);

  // 自动刷新逻辑：当有新数据时更新图表
  const onChartReady = useCallback((chart) => {
    chartRef.current = chart;
  }, []);

  if (data.length === 0) {
    return (
      <div
        style={{
          height: `${height}px`,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          color: 'var(--text-muted)',
          fontSize: '14px',
        }}
      >
        {onRefresh ? (
          <button
            onClick={onRefresh}
            style={{
              padding: '8px 16px',
              borderRadius: '6px',
              border: '1px solid var(--border)',
              background: 'var(--surface)',
              color: 'var(--text-secondary)',
              cursor: 'pointer',
            }}
          >
            加载 K 线数据
          </button>
        ) : (
          '暂无数据'
        )}
      </div>
    );
  }

  return (
    <ReactECharts
      option={option}
      style={{ height: `${height}px`, width: '100%' }}
      theme="dark"
      onChartReady={onChartReady}
      opts={{ renderer: 'canvas' }}
      notMerge={true}
      lazyUpdate={false}
    />
  );
}
