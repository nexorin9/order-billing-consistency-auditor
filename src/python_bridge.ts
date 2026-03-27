/**
 * Python-Node.js 桥接模块
 * Python-Node.js Bridge Module
 *
 * 提供 Python CLI 和 TypeScript CLI 之间的桥接调用功能
 */

import { spawn, ChildProcess } from 'child_process';
import * as path from 'path';
import * as fs from 'fs';

// ==================== 类型定义 ====================

/** Python 脚本执行结果 */
export interface PythonResult {
  success: boolean;
  output: string;
  error: string;
  exitCode: number | null;
}

/** 进度回调函数类型 */
export type ProgressCallback = (progress: ProgressInfo) => void;

/** 进度信息 */
export interface ProgressInfo {
  stage: string;
  message: string;
  percent?: number;
}

/** PythonBridge 配置选项 */
export interface PythonBridgeOptions {
  /** Python 解释器路径，默认 'python' */
  pythonPath?: string;
  /** 默认超时时间（毫秒），默认 300000（5分钟） */
  timeout?: number;
  /** 是否显示详细日志 */
  verbose?: boolean;
  /** 进度回调函数 */
  onProgress?: ProgressCallback;
  /** 工作目录 */
  cwd?: string;
  /** 环境变量 */
  env?: NodeJS.ProcessEnv;
}

/** 审计命令参数 */
export interface AuditOptions {
  orders: string;
  charges: string;
  output?: string;
  format?: 'json' | 'markdown';
  llm?: boolean;
  verbose?: boolean;
  config?: string;
}

/** 匹配命令参数 */
export interface MatchOptions {
  orders: string;
  charges: string;
  window?: number;
  threshold?: number;
  output?: string;
  verbose?: boolean;
}

/** 规则检查命令参数 */
export interface RulesOptions {
  orders: string;
  charges: string;
  rules?: string;
  output?: string;
  verbose?: boolean;
}

/** 报告生成命令参数 */
export interface ReportOptions {
  matches: string;
  format?: 'json' | 'markdown';
  output?: string;
  verbose?: boolean;
}

/** 演示命令参数 */
export interface DemoOptions {
  verbose?: boolean;
}

// ==================== 常量 ====================

const DEFAULT_TIMEOUT = 300000; // 5分钟
const DEFAULT_PYTHON = 'python';

// ==================== 核心类 ====================

/**
 * Python 桥接器
 * 提供与 Python CLI 交互的统一接口
 */
export class PythonBridge {
  private pythonPath: string;
  private timeout: number;
  private verbose: boolean;
  private onProgress?: ProgressCallback;
  private cwd?: string;
  private env?: NodeJS.ProcessEnv;

  constructor(options: PythonBridgeOptions = {}) {
    this.pythonPath = options.pythonPath || DEFAULT_PYTHON;
    this.timeout = options.timeout || DEFAULT_TIMEOUT;
    this.verbose = options.verbose || false;
    this.onProgress = options.onProgress;
    this.cwd = options.cwd;
    this.env = options.env;
  }

  /**
   * 获取 main.py 的路径
   */
  private getMainScriptPath(): string {
    // main.py 在 src/ 目录下
    // __dirname 在 dist/ 时,需要回退到 src/ 目录
    const srcDir = __dirname;
    // 如果在 dist/ 目录下,需要回退两级再进入 src/
    const projectRoot = path.dirname(srcDir);
    return path.join(projectRoot, 'src', 'main.py');
  }

  /**
   * 检查 Python 解释器是否可用
   */
  async checkPython(): Promise<{ available: boolean; version: string }> {
    return new Promise((resolve) => {
      const proc = spawn(this.pythonPath, ['--version'], {
        shell: true,
        stdio: 'pipe'
      });

      let version = '';
      proc.stdout.on('data', (data) => {
        version += data.toString();
      });
      proc.stderr.on('data', (data) => {
        version += data.toString();
      });

      proc.on('close', (code) => {
        resolve({
          available: code === 0,
          version: version.trim()
        });
      });

      proc.on('error', () => {
        resolve({
          available: false,
          version: ''
        });
      });
    });
  }

  /**
   * 检查 main.py 是否存在
   */
  checkMainScript(): boolean {
    const mainPath = this.getMainScriptPath();
    return fs.existsSync(mainPath);
  }

  /**
   * 报告进度
   */
  private reportProgress(stage: string, message: string, percent?: number): void {
    if (this.onProgress) {
      this.onProgress({ stage, message, percent });
    }
    if (this.verbose) {
      console.log(`[${stage}] ${message}${percent !== undefined ? ` (${percent}%)` : ''}`);
    }
  }

  /**
   * 执行 Python 脚本
   */
  async runPython(args: string[], commandName: string): Promise<PythonResult> {
    const mainPath = this.getMainScriptPath();

    // 检查 main.py 是否存在
    if (!fs.existsSync(mainPath)) {
      return {
        success: false,
        output: '',
        error: `main.py not found at: ${mainPath}\nPlease ensure the Python backend is implemented.`,
        exitCode: null
      };
    }

    const fullArgs = [mainPath, ...args];

    if (this.verbose) {
      this.reportProgress(commandName, `Executing: ${this.pythonPath} ${fullArgs.join(' ')}`);
    }

    return new Promise((resolve) => {
      let output = '';
      let error = '';
      let isResolved = false;
      let timeoutHandle: NodeJS.Timeout | null = null;

      const pythonProcess = spawn(this.pythonPath, fullArgs, {
        shell: true,
        stdio: 'pipe',
        cwd: this.cwd,
        env: { ...process.env, ...this.env }
      });

      // 设置超时
      if (this.timeout > 0) {
        timeoutHandle = setTimeout(() => {
          if (!isResolved) {
            isResolved = true;
            pythonProcess.kill('SIGTERM');
            resolve({
              success: false,
              output,
              error: `Command timed out after ${this.timeout}ms`,
              exitCode: null
            });
          }
        }, this.timeout);
      }

      // 收集 stdout
      pythonProcess.stdout?.on('data', (data) => {
        const text = data.toString();
        output += text;
        // 尝试解析进度信息
        this.parseProgressOutput(text, commandName);
      });

      // 收集 stderr
      pythonProcess.stderr?.on('data', (data) => {
        error += data.toString();
      });

      // 处理进程关闭
      pythonProcess.on('close', (code) => {
        if (timeoutHandle) {
          clearTimeout(timeoutHandle);
        }
        if (!isResolved) {
          isResolved = true;
          resolve({
            success: code === 0,
            output,
            error,
            exitCode: code
          });
        }
      });

      // 处理进程错误
      pythonProcess.on('error', (err) => {
        if (timeoutHandle) {
          clearTimeout(timeoutHandle);
        }
        if (!isResolved) {
          isResolved = true;
          resolve({
            success: false,
            output: '',
            error: `Failed to start Python process: ${err.message}`,
            exitCode: null
          });
        }
      });
    });
  }

  /**
   * 解析进度输出
   */
  private parseProgressOutput(text: string, commandName: string): void {
    // 支持进度格式: [PROGRESS:stage:message:percent]
    const progressRegex = /\[PROGRESS:([^:]+):([^:]+):(\d+)\]/g;
    let match;
    while ((match = progressRegex.exec(text)) !== null) {
      const [, stage, message, percentStr] = match;
      const percent = parseInt(percentStr, 10);
      this.reportProgress(stage, message, percent);
    }
  }

  /**
   * 执行审计命令
   */
  async audit(options: AuditOptions): Promise<PythonResult> {
    const args: string[] = [];

    if (options.orders) args.push('--orders', options.orders);
    if (options.charges) args.push('--charges', options.charges);
    if (options.output) args.push('--output', options.output);
    if (options.format) args.push('--format', options.format);
    if (options.llm) args.push('--llm');
    if (options.verbose) args.push('--verbose');
    if (options.config) args.push('--config', options.config);

    return this.runPython(args, 'audit');
  }

  /**
   * 执行匹配命令
   */
  async match(options: MatchOptions): Promise<PythonResult> {
    const args: string[] = ['match'];

    if (options.orders) args.push('--orders', options.orders);
    if (options.charges) args.push('--charges', options.charges);
    if (options.window !== undefined) args.push('--window', String(options.window));
    if (options.threshold !== undefined) args.push('--threshold', String(options.threshold));
    if (options.output) args.push('--output', options.output);
    if (options.verbose) args.push('--verbose');

    return this.runPython(args, 'match');
  }

  /**
   * 执行规则检查命令
   */
  async rules(options: RulesOptions): Promise<PythonResult> {
    const args: string[] = ['rules'];

    if (options.orders) args.push('--orders', options.orders);
    if (options.charges) args.push('--charges', options.charges);
    if (options.rules) args.push('--rules', options.rules);
    if (options.output) args.push('--output', options.output);
    if (options.verbose) args.push('--verbose');

    return this.runPython(args, 'rules');
  }

  /**
   * 执行报告生成命令
   */
  async report(options: ReportOptions): Promise<PythonResult> {
    const args: string[] = ['report'];

    if (options.matches) args.push('--matches', options.matches);
    if (options.format) args.push('--format', options.format);
    if (options.output) args.push('--output', options.output);
    if (options.verbose) args.push('--verbose');

    return this.runPython(args, 'report');
  }

  /**
   * 执行演示命令
   */
  async demo(options: DemoOptions = {}): Promise<PythonResult> {
    const args: string[] = ['demo'];

    if (options.verbose) args.push('--verbose');

    return this.runPython(args, 'demo');
  }

  /**
   * 静态工厂方法：创建默认配置的桥接器
   */
  static createDefault(): PythonBridge {
    return new PythonBridge();
  }

  /**
   * 静态工厂方法：创建带进度回调的桥接器
   */
  static createWithProgress(onProgress: ProgressCallback): PythonBridge {
    return new PythonBridge({ onProgress });
  }

  /**
   * 静态工厂方法：创建带详细日志的桥接器
   */
  static createVerbose(): PythonBridge {
    return new PythonBridge({ verbose: true });
  }
}

// ==================== 便捷函数 ====================

/**
 * 执行 Python 脚本的便捷函数
 */
export async function runPythonScript(
  args: string[],
  options: PythonBridgeOptions = {}
): Promise<PythonResult> {
  const bridge = new PythonBridge(options);
  return bridge.runPython(args, 'python');
}

/**
 * 创建桥接器实例的便捷函数
 */
export function createPythonBridge(options?: PythonBridgeOptions): PythonBridge {
  return new PythonBridge(options);
}

// ==================== 导出默认实例 ====================

export default PythonBridge;
