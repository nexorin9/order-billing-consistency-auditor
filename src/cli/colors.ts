/**
 * CLI 配色和格式化工具
 * 提供彩色输出、表格格式化、进度条等功能
 */

import chalk from 'chalk';
import ora, { Ora } from 'ora';

// 配色输出函数
export const colors = {
  success: (msg: string) => chalk.green(msg),
  error: (msg: string) => chalk.red(msg),
  warning: (msg: string) => chalk.yellow(msg),
  info: (msg: string) => chalk.cyan(msg),
  primary: (msg: string) => chalk.blue(msg),
  secondary: (msg: string) => chalk.gray(msg),
  bold: (msg: string) => chalk.bold(msg),
  inverse: (msg: string) => chalk.inverse(msg),
};

// 表格格式化类型
export interface TableColumn {
  header: string;
  key: string;
  width?: number;
  align?: 'left' | 'center' | 'right';
  color?: chalk.Chalk;
}

export interface TableOptions {
  borderColor?: chalk.Chalk;
  headerColor?: chalk.Chalk;
  compact?: boolean;
}

/**
 * 格式化表格输出
 */
export function formatTable(
  data: Record<string, string | number>[],
  columns: TableColumn[],
  options: TableOptions = {}
): string {
  const { borderColor = chalk.gray, headerColor = chalk.bold.cyan, compact = false } = options;

  // 计算每列宽度
  const colWidths = columns.map((col) => {
    const headerWidth = col.header.length;
    const dataWidth = Math.max(
      ...data.map((row) => String(row[col.key] ?? '').length)
    );
    return Math.max(headerWidth, dataWidth, col.width ?? 0);
  });

  const totalWidth = colWidths.reduce((a, b) => a + b, 0) + columns.length * 3 + 1;

  // 顶部边框
  let result = borderColor('┌' + '─'.repeat(totalWidth - 2) + '┐') + '\n';

  // 表头
  let headerRow = borderColor('│');
  columns.forEach((col, i) => {
    const cell = headerColor(padString(col.header, colWidths[i], col.align));
    headerRow += ` ${cell} ${borderColor('│')}`;
  });
  result += headerRow + '\n';

  // 表头与数据分隔
  result += borderColor('├' + columns.map((_, i) => '─'.repeat(colWidths[i] + 2)).join('┼') + '┤') + '\n';

  // 数据行
  data.forEach((row) => {
    let dataRow = borderColor('│');
    columns.forEach((col, i) => {
      const value = String(row[col.key] ?? '');
      const coloredValue = col.color ? col.color(padString(value, colWidths[i], col.align)) : padString(value, colWidths[i], col.align);
      dataRow += ` ${coloredValue} ${borderColor('│')}`;
    });
    result += dataRow + '\n';
  });

  // 底部边框
  result += borderColor('└' + columns.map((_, i) => '─'.repeat(colWidths[i] + 2)).join('┴') + '┘');

  return result;
}

/**
 * 字符串填充
 */
function padString(str: string, width: number, align: 'left' | 'center' | 'right' = 'left'): string {
  const strWidth = stringWidth(str);
  const padding = width - strWidth;

  if (padding <= 0) return str;

  switch (align) {
    case 'center':
      return ' '.repeat(Math.floor(padding / 2)) + str + ' '.repeat(Math.ceil(padding / 2));
    case 'right':
      return ' '.repeat(padding) + str;
    default:
      return str + ' '.repeat(padding);
  }
}

/**
 * 获取字符串显示宽度（处理中文）
 */
function stringWidth(str: string): number {
  let width = 0;
  for (const char of str) {
    width += char.charCodeAt(0) > 255 ? 2 : 1;
  }
  return width;
}

/**
 * 进度条类
 */
export class ProgressBar {
  private total: number;
  private current: number = 0;
  private startTime: number;
  private barWidth: number;
  private prefix: string;
  private spinner: Ora | null = null;

  constructor(total: number, prefix: string = '进度', barWidth: number = 30) {
    this.total = total;
    this.barWidth = barWidth;
    this.prefix = prefix;
    this.startTime = Date.now();
  }

  /**
   * 开始进度条
   */
  start(): void {
    this.current = 0;
    this.startTime = Date.now();
    this.spinner = ora({
      text: this.render(),
      prefixText: '',
    }).start();
  }

  /**
   * 更新进度
   */
  update(current: number): void {
    this.current = Math.min(current, this.total);
    if (this.spinner) {
      this.spinner.text = this.render();
    }
  }

  /**
   * 递增进度
   */
  increment(step: number = 1): void {
    this.current = Math.min(this.current + step, this.total);
    if (this.spinner) {
      this.spinner.text = this.render();
    }
  }

  /**
   * 完成进度条
   */
  succeed(message?: string): void {
    if (this.spinner) {
      this.spinner.succeed(message ?? this.render());
      this.spinner = null;
    }
  }

  /**
   * 失败
   */
  fail(message?: string): void {
    if (this.spinner) {
      this.spinner.fail(message ?? this.render());
      this.spinner = null;
    }
  }

  /**
   * 渲染进度条
   */
  private render(): string {
    const percentage = this.total > 0 ? Math.round((this.current / this.total) * 100) : 0;
    const filled = Math.round((this.barWidth * this.current) / this.total);
    const empty = this.barWidth - filled;

    const elapsed = Date.now() - this.startTime;
    const speed = this.current > 0 ? elapsed / this.current : 0;
    const remaining = (this.total - this.current) * speed;

    const bar = chalk.green('█'.repeat(filled)) + chalk.gray('░'.repeat(empty));
    const percentStr = chalk.cyan(`${percentage}%`);
    const countStr = chalk.gray(`${this.current}/${this.total}`);
    const timeStr = remaining > 0 ? chalk.gray(` ${formatDuration(remaining)}`) : chalk.green(' 完成');

    return `${this.prefix} ${bar} ${percentStr} ${countStr}${timeStr}`;
  }
}

/**
 * 格式化时长
 */
function formatDuration(ms: number): string {
  const seconds = Math.floor(ms / 1000);
  const minutes = Math.floor(seconds / 60);
  const hours = Math.floor(minutes / 60);

  if (hours > 0) {
    return `${hours}h ${minutes % 60}m`;
  } else if (minutes > 0) {
    return `${minutes}m ${seconds % 60}s`;
  } else {
    return `${seconds}s`;
  }
}

/**
 * 审计结果统计类型
 */
export interface AuditSummaryStats {
  totalPatients: number;
  totalOrders: number;
  totalCharges: number;
  matchedPairs: number;
  matchRate: string;
  anomaliesFound: number;
  criticalAnomalies: number;
  highAnomalies: number;
  mediumAnomalies: number;
  lowAnomalies: number;
  executionTime: string;
}

/**
 * 美化输出审计摘要统计
 */
export function formatAuditSummary(stats: AuditSummaryStats): string {
  const lines: string[] = [];

  // 标题
  lines.push('');
  lines.push(chalk.bold.cyan('═══════════════════════════════════════════════════════════════'));
  lines.push(chalk.bold.cyan('                    医嘱计费一致性审计报告摘要                      '));
  lines.push(chalk.bold.cyan('═══════════════════════════════════════════════════════════════'));
  lines.push('');

  // 基本统计
  lines.push(chalk.bold('【数据概览】'));
  lines.push(formatTable(
    [
      { metric: '审计患者数', value: String(stats.totalPatients) },
      { metric: '医嘱记录数', value: String(stats.totalOrders) },
      { metric: '计费记录数', value: String(stats.totalCharges) },
      { metric: '匹配成功数', value: String(stats.matchedPairs) },
      { metric: '匹配率', value: stats.matchRate },
    ],
    [
      { header: '指标', key: 'metric', width: 15 },
      { header: '数值', key: 'value', width: 20, align: 'right' },
    ],
    { compact: true }
  ).split('\n').map((l: string) => '  ' + l).join('\n'));

  lines.push('');

  // 异常统计
  lines.push(chalk.bold('【异常检测】'));
  lines.push(formatTable(
    [
      { severity: '严重', count: String(stats.criticalAnomalies) },
      { severity: '高危', count: String(stats.highAnomalies) },
      { severity: '中危', count: String(stats.mediumAnomalies) },
      { severity: '低危', count: String(stats.lowAnomalies) },
    ],
    [
      { header: '严重度', key: 'severity', width: 10 },
      { header: '数量', key: 'count', width: 10, align: 'right' },
    ],
    { compact: true }
  ).split('\n').map((l: string) => '  ' + l).join('\n'));

  lines.push('');
  lines.push(`  ${chalk.bold('异常总计:')} ${chalk.cyan(String(stats.anomaliesFound))} 条`);

  lines.push('');

  // 执行信息
  lines.push(chalk.gray(`  执行耗时: ${stats.executionTime}`));
  lines.push('');
  lines.push(chalk.bold.cyan('═══════════════════════════════════════════════════════════════'));
  lines.push('');

  return lines.join('\n');
}

/**
 * 异常列表格式化输出
 */
export function formatAnomalyList(anomalies: {
  type: string;
  severity: string;
  orderId?: string;
  chargeId?: string;
  description: string;
}[], limit: number = 20): string {
  const lines: string[] = [];

  lines.push(chalk.bold.yellow('\n⚠️  异常详情（按严重度排序）\n'));

  const severityOrder = ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'];
  const severityColors: Record<string, (msg: string) => string> = {
    CRITICAL: chalk.bgRed.white.bold,
    HIGH: chalk.red,
    MEDIUM: chalk.yellow,
    LOW: chalk.green,
  };

  const sortedAnomalies = [...anomalies].sort((a, b) => {
    return severityOrder.indexOf(a.severity) - severityOrder.indexOf(b.severity);
  });

  const displayAnomalies = sortedAnomalies.slice(0, limit);

  displayAnomalies.forEach((anomaly, index) => {
    const severityLabel = severityColors[anomaly.severity]?.(`[${anomaly.severity}]`) ?? anomaly.severity;
    const typeLabel = chalk.cyan(`[${anomaly.type}]`);

    lines.push(`  ${chalk.bold(String(index + 1).padStart(3, '0'))} ${severityLabel} ${typeLabel}`);

    if (anomaly.orderId) {
      lines.push(`     ${chalk.gray('医嘱ID:')} ${anomaly.orderId}`);
    }
    if (anomaly.chargeId) {
      lines.push(`     ${chalk.gray('计费ID:')} ${anomaly.chargeId}`);
    }
    lines.push(`     ${chalk.gray('描述:')} ${anomaly.description}`);
    lines.push('');
  });

  if (sortedAnomalies.length > limit) {
    lines.push(chalk.gray(`  ... 还有 ${sortedAnomalies.length - limit} 条异常未显示`));
  }

  return lines.join('\n');
}

/**
 * 分隔线
 */
export function divider(char: string = '─', width: number = 60): string {
  return chalk.gray(char.repeat(width));
}

/**
 * 空行
 */
export function blank(): string {
  return '';
}

/**
 * 标题输出
 */
export function sectionTitle(title: string): string {
  return chalk.bold.cyan(`\n◆ ${title}\n`);
}

/**
 * 列表项输出
 */
export function listItem(label: string, value: string | number, colorizeValue: boolean = true): string {
  const valueStr = colorizeValue ? chalk.green(String(value)) : String(value);
  return `  ${chalk.gray('•')} ${label}: ${valueStr}`;
}

/**
 * 键值对输出
 */
export function keyValue(key: string, value: string | number): string {
  return `  ${chalk.blue(key)}: ${chalk.white(String(value))}`;
}
