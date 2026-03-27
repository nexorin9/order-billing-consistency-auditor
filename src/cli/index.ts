#!/usr/bin/env node

/**
 * 医嘱计费一致性审计器 - CLI入口
 * Order Billing Consistency Auditor - CLI Entry Point
 */

import { Command } from 'commander';
import { auditCommand } from './commands/audit';
import { matchCommand } from './commands/match';
import { rulesCommand } from './commands/rules';
import { reportCommand } from './commands/report';
import { demoCommand } from './commands/demo';
import { version } from '../version';

const program = new Command();

// 程序基本信息
program
  .name('billing-audit')
  .description('医嘱计费一致性审计器 - 自动比对HIS医嘱数据与医保计费明细，检测计费异常')
  .version(version)
  .usage('<command> [options]');

// 注册子命令
program.addCommand(auditCommand);
program.addCommand(matchCommand);
program.addCommand(rulesCommand);
program.addCommand(reportCommand);
program.addCommand(demoCommand);

// 错误处理
program.on('command:*', () => {
  console.error('无效的命令，请使用 --help 查看可用命令。');
  process.exit(1);
});

// 显示帮助
program.on('--help', () => {
  console.log('');
  console.log('示例:');
  console.log('  $ billing-audit audit --orders data/orders.csv --charges data/charges.csv');
  console.log('  $ billing-audit demo');
  console.log('  $ billing-audit --version');
});

// 解析命令行参数
program.parse(process.argv);

// 如果没有提供任何命令，显示帮助
if (!process.argv.slice(2).length) {
  program.outputHelp();
}
