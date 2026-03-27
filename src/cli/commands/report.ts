/**
 * report 命令 - 生成报告
 */

import { Command } from 'commander';
import chalk from 'chalk';
import ora from 'ora';
import { spawn } from 'child_process';
import * as path from 'path';
import * as fs from 'fs';

export const reportCommand = new Command('report')
  .description('基于已有匹配结果生成报告')
  .requiredOption('-m, --matches <path>', '匹配结果JSON文件路径')
  .option('-f, --format <format>', '报告格式: json|markdown（默认: markdown）', 'markdown')
  .option('-O, --output <path>', '输出报告路径')
  .option('-v, --verbose', '显示详细日志')
  .action(async (options) => {
    const spinner = ora('正在生成报告...').start();

    try {
      // 验证输入文件
      if (!fs.existsSync(options.matches)) {
        spinner.fail(`匹配结果文件不存在: ${options.matches}`);
        process.exit(1);
      }

      spinner.text = '正在生成审计报告...';

      // 调用Python后端
      const pythonScript = path.join(__dirname, '..', '..', 'main.py');
      const args = [
        pythonScript,
        'report',
        '--matches', options.matches,
        '--format', options.format
      ];

      if (options.output) {
        args.push('--output', options.output);
      }
      if (options.verbose) {
        args.push('--verbose');
      }

      const result = await runPythonScript(args);

      if (result.success) {
        spinner.succeed(chalk.green('报告生成完成！'));
        console.log('\n' + result.output);
      } else {
        spinner.fail(chalk.red('报告生成失败'));
        console.error(chalk.red(result.error));
        process.exit(1);
      }
    } catch (error) {
      spinner.fail(chalk.red('报告生成过程中出错'));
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
