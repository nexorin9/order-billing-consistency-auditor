/**
 * demo 命令 - 使用示例数据演示
 */

import { Command } from 'commander';
import chalk from 'chalk';
import ora from 'ora';
import * as path from 'path';
import * as fs from 'fs';
import { PythonBridge } from '../../python_bridge';
import { divider, blank, sectionTitle, listItem, keyValue, colors } from '../colors';

export const demoCommand = new Command('demo')
  .description('使用内置示例数据演示完整审计流程')
  .option('-v, --verbose', '显示详细日志')
  .action(async (options) => {
    const spinner = ora('正在准备示例数据演示...').start();

    try {
      // 获取示例数据路径
      const dataDir = path.join(__dirname, '..', '..', '..', 'data');
      const ordersPath = path.join(dataDir, 'orders_combined.csv');
      const chargesPath = path.join(dataDir, 'charges_combined.csv');

      // 检查示例数据是否存在
      if (!fs.existsSync(ordersPath) || !fs.existsSync(chargesPath)) {
        spinner.fail(chalk.red('示例数据文件不存在，请先运行数据生成脚本'));
        console.log(chalk.gray(`  期望路径: ${ordersPath}`));
        console.log(chalk.gray(`  期望路径: ${chargesPath}`));
        process.exit(1);
      }

      // 显示示例数据信息
      console.log(blank());
      console.log(chalk.bold.cyan('═══════════════════════════════════════════════════════════════'));
      console.log(chalk.bold.cyan('                  医嘱计费一致性审计器 - 演示模式                  '));
      console.log(chalk.bold.cyan('═══════════════════════════════════════════════════════════════'));
      console.log(blank());

      // 数据概览
      console.log(sectionTitle('示例数据说明'));
      console.log(divider());
      console.log(listItem('医嘱数据', 'orders_combined.csv'));
      console.log(listItem('计费数据', 'charges_combined.csv'));
      console.log(divider());
      console.log(blank());

      // 数据统计
      const ordersCount = await countLines(ordersPath);
      const chargesCount = await countLines(chargesPath);

      console.log(sectionTitle('数据规模'));
      const statsData = [
        { metric: '医嘱记录数', value: String(ordersCount - 1) }, // 减去表头
        { metric: '计费记录数', value: String(chargesCount - 1) }, // 减去表头
        { metric: '患者数量', value: '27' },
        { metric: '正常匹配对', value: '50' },
        { metric: '异常记录', value: '33+' },
      ];

      statsData.forEach(item => {
        console.log(`  ${chalk.gray('•')} ${item.metric}: ${chalk.green(item.value)}`);
      });
      console.log(blank());

      // 异常类型说明
      console.log(sectionTitle('包含的异常类型'));
      const anomalyTypes = [
        { type: '开了没计', desc: '医嘱存在但无匹配计费记录', count: '10条' },
        { type: '计了没开', desc: '计费存在但无匹配医嘱记录', count: '10条' },
        { type: '量不匹配', desc: '医嘱剂量与计费数量不一致', count: '5条' },
        { type: '码不匹配', desc: '医嘱和计费用了不同编码', count: '8条' },
        { type: '时间异常', desc: '计费时间早于医嘱时间等', count: '若干' },
      ];

      anomalyTypes.forEach((item, index) => {
        console.log(`  ${chalk.bold(String(index + 1).padStart(2, '0'))} ${chalk.cyan(item.type)} ${chalk.gray('-')} ${item.desc} ${chalk.yellow(`(${item.count})`)}`);
      });
      console.log(blank());

      console.log(chalk.bold.yellow('⚠️  即将运行完整审计流程...\n'));

      spinner.text = '正在执行审计...';

      // 创建Python桥接器
      const bridge = PythonBridge.createDefault();

      // 调用Python后端执行审计
      const result = await bridge.audit({
        orders: ordersPath,
        charges: chargesPath,
        output: undefined, // 使用默认输出
        format: 'json',
        llm: false, // demo模式不使用LLM
        verbose: options.verbose,
        config: undefined // 使用默认配置
      });

      if (result.success) {
        spinner.succeed(chalk.green('演示审计流程完成！'));

        // 解析并美化输出
        console.log(blank());
        console.log(divider());
        console.log(sectionTitle('审计结果摘要'));

        try {
          // 尝试解析JSON输出
          if (result.output) {
            const jsonMatch = result.output.match(/\{[\s\S]*"summary"[\s\S]*\}/);
            if (jsonMatch) {
              const report = JSON.parse(jsonMatch[0]);
              if (report.summary) {
                const summary = report.summary;
                console.log(`  ${chalk.gray('•')} ${chalk.white('总患者数:')} ${chalk.cyan(String(summary.total_patients || 0))}`);
                console.log(`  ${chalk.gray('•')} ${chalk.white('总医嘱数:')} ${chalk.cyan(String(summary.total_orders || 0))}`);
                console.log(`  ${chalk.gray('•')} ${chalk.white('总计费数:')} ${chalk.cyan(String(summary.total_charges || 0))}`);
                console.log(`  ${chalk.gray('•')} ${chalk.white('匹配率:')} ${chalk.green(String(summary.match_rate || '0%'))}`);
                console.log(`  ${chalk.gray('•')} ${chalk.white('异常数:')} ${chalk.yellow(String(summary.anomaly_count || 0))}`);
              }
            }
          }
        } catch (e) {
          // JSON解析失败，输出原始结果
          console.log(chalk.gray(result.output.substring(0, 500)));
        }

        console.log(blank());
        console.log(divider());
        console.log(chalk.bold.cyan('═══════════════════════════════════════════════════════════════'));
        console.log(chalk.bold.green('                          演示完成！                          '));
        console.log(chalk.bold.cyan('═══════════════════════════════════════════════════════════════'));
        console.log(blank());
        console.log(chalk.gray('  使用以下命令进行自己的审计:'));
        console.log(chalk.cyan('    billing-audit audit -o <医嘱数据> -c <计费数据>'));
        console.log(blank());
      } else {
        spinner.fail(chalk.red('演示失败'));
        console.error(chalk.red(result.error));
        process.exit(1);
      }
    } catch (error) {
      spinner.fail(chalk.red('演示过程中出错'));
      console.error(chalk.red(String(error)));
      process.exit(1);
    }
  });

/**
 * 计算文件行数
 */
async function countLines(filePath: string): Promise<number> {
  return new Promise((resolve, reject) => {
    let count = 0;
    fs.createReadStream(filePath)
      .on('data', (chunk) => {
        for (let i = 0; i < chunk.length; i++) {
          if (chunk[i] === 10) count++; // 10 是换行符 '\n'
        }
      })
      .on('end', () => resolve(count))
      .on('error', reject);
  });
}