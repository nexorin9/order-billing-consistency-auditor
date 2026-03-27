/**
 * match 命令 - 单独运行匹配
 */

import { Command } from 'commander';
import chalk from 'chalk';
import ora from 'ora';
import { spawn } from 'child_process';
import * as path from 'path';
import * as fs from 'fs';

export const matchCommand = new Command('match')
  .description('单独运行医嘱-计费匹配流程')
  .requiredOption('-o, --orders <path>', '医嘱数据CSV文件路径')
  .requiredOption('-c, --charges <path>', '计费数据CSV文件路径')
  .option('-w, --window <days>', '时间窗口天数（默认: 7）', '7')
  .option('-t, --threshold <threshold>', '模糊匹配相似度阈值（默认: 0.7）', '0.7')
  .option('-O, --output <path>', '输出JSON文件路径')
  .option('-v, --verbose', '显示详细日志')
  .action(async (options) => {
    const spinner = ora('正在执行匹配...').start();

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

      spinner.text = '正在运行匹配引擎...';

      // 调用Python后端
      const pythonScript = path.join(__dirname, '..', '..', 'main.py');
      const args = [
        pythonScript,
        'match',
        '--orders', options.orders,
        '--charges', options.charges,
        '--window', options.window,
        '--threshold', options.threshold
      ];

      if (options.output) {
        args.push('--output', options.output);
      }
      if (options.verbose) {
        args.push('--verbose');
      }

      const result = await runPythonScript(args);

      if (result.success) {
        spinner.succeed(chalk.green('匹配完成！'));
        console.log('\n' + result.output);
      } else {
        spinner.fail(chalk.red('匹配失败'));
        console.error(chalk.red(result.error));
        process.exit(1);
      }
    } catch (error) {
      spinner.fail(chalk.red('匹配过程中出错'));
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
