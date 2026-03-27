/**
 * audit 命令 - 主审计功能
 */

import { Command } from 'commander';
import chalk from 'chalk';
import ora from 'ora';
import * as fs from 'fs';
import { PythonBridge } from '../../python_bridge';

export const auditCommand = new Command('audit')
  .description('运行完整审计流程：加载数据 → 匹配 → 规则检测 → 报告生成')
  .requiredOption('-o, --orders <path>', '医嘱数据CSV文件路径')
  .requiredOption('-c, --charges <path>', '计费数据CSV文件路径')
  .option('-O, --output <path>', '输出报告路径（默认: output/audit_report.md）')
  .option('-f, --format <format>', '报告格式: json|markdown（默认: json）', 'json')
  .option('-l, --llm', '启用LLM分析（需要OPENAI_API_KEY环境变量）')
  .option('-v, --verbose', '显示详细日志')
  .option('--config <path>', '配置文件路径（默认: config.json）')
  .action(async (options) => {
    const spinner = ora('正在初始化审计流程...').start();

    try {
      // 验证输入文件
      if (!fs.existsSync(options.orders)) {
        spinner.fail(`医嘱数据文件不存在: ${options.orders}`);
        process.exit(1);
      }
      if (!fs.existsSync(options.charges)) {
        spinner.fail(`计费数据文件不存在: ${options.charges}`);
        process.exit(1);
      }

      spinner.text = '正在执行审计...';

      // 创建Python桥接器
      const bridge = PythonBridge.createDefault();

      // 调用Python后端
      const result = await bridge.audit({
        orders: options.orders,
        charges: options.charges,
        output: options.output,
        format: options.format as 'json' | 'markdown',
        llm: options.llm,
        verbose: options.verbose,
        config: options.config
      });

      if (result.success) {
        spinner.succeed(chalk.green('审计完成！'));
        console.log('\n' + result.output);
      } else {
        spinner.fail(chalk.red('审计失败'));
        console.error(chalk.red(result.error));
        process.exit(1);
      }
    } catch (error) {
      spinner.fail(chalk.red('审计过程中出错'));
      console.error(chalk.red(String(error)));
      process.exit(1);
    }
  });
