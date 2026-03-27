/**
 * rules 命令 - 单独运行规则检查
 */

import { Command } from 'commander';
import chalk from 'chalk';
import ora from 'ora';
import { spawn } from 'child_process';
import * as path from 'path';
import * as fs from 'fs';

export const rulesCommand = new Command('rules')
  .description('单独运行异常检测规则')
  .requiredOption('-o, --orders <path>', '医嘱数据CSV文件路径')
  .requiredOption('-c, --charges <path>', '计费数据CSV文件路径')
  .option('-r, --rules <rules>', '启用的规则列表（逗号分隔，默认全部）')
  .option('-O, --output <path>', '输出JSON文件路径')
  .option('-v, --verbose', '显示详细日志')
  .action(async (options) => {
    const spinner = ora('正在执行规则检查...').start();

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

      spinner.text = '正在运行规则引擎...';

      // 调用Python后端
      const pythonScript = path.join(__dirname, '..', '..', 'main.py');
      const args = [
        pythonScript,
        'rules',
        '--orders', options.orders,
        '--charges', options.charges
      ];

      if (options.rules) {
        args.push('--rules', options.rules);
      }
      if (options.output) {
        args.push('--output', options.output);
      }
      if (options.verbose) {
        args.push('--verbose');
      }

      const result = await runPythonScript(args);

      if (result.success) {
        spinner.succeed(chalk.green('规则检查完成！'));
        console.log('\n' + result.output);
      } else {
        spinner.fail(chalk.red('规则检查失败'));
        console.error(chalk.red(result.error));
        process.exit(1);
      }
    } catch (error) {
      spinner.fail(chalk.red('规则检查过程中出错'));
      console.error(chalk.red(String(error)));
      process.exit(1);
    }
  });

// Python子进程调用辅助函数
function runPythonScript(args: string[]): Promise<{ success: boolean; output: string; error: string }> {
  return new Promise((resolve) => {
    const pythonProcess = spawn('python', args, {
      shell: true,
      stdio: 'pipe'
    });

    let output = '';
    let error = '';

    pythonProcess.stdout.on('data', (data) => {
      output += data.toString();
    });

    pythonProcess.stderr.on('data', (data) => {
      error += data.toString();
    });

    pythonProcess.on('close', (code) => {
      resolve({
        success: code === 0,
        output,
        error
      });
    });

    pythonProcess.on('error', (err) => {
      resolve({
        success: false,
        output: '',
        error: err.message
      });
    });
  });
}
