# vps-ai-guardian

自动化 VPS 健康指标采集、Gemini AI 故障诊断与 Telegram 分段推送工具。

## 项目结构

- `monitor.py`：采集系统 CPU、内存、磁盘、负载与运行状态指标
- `diagnose.py`：读取巡检数据与 `.env` 配置，调用 Gemini 生成诊断报告并分段推送至 Telegram
- `.env.example`：环境变量配置模板（实际密钥保存在本地 `.env`，已由 `.gitignore` 排除）
- `.gitignore`：排除敏感凭证、日志文件与临时输出

## 快速开始

1. 复制 `.env.example` 为 `.env` 并填入真实配置。
2. 手动运行巡检与诊断：
   ```bash
   python3 diagnose.py
   ```
3. 配置每日定时任务（例如每天上午 09:00 执行并记录日志）：
   ```bash
   0 9 * * * cd /root/projects/vps-ai-guardian && /usr/bin/python3 diagnose.py >> /root/projects/vps-ai-guardian/diagnose.log 2>&1
   ```

## 实战经验与排障记录

- **模型可用性与高负载切换**：部分旧型号可能下线返回 `404`，高峰期也可能遇到 `503` 过载，建议按实际可用模型切换轻量/高效模型。
- **网络超时与重试**：直连 API 偶发读取超时时，可将请求超时调大（如 `90` 秒）并配合重试机制。
- **环境兼容**：Python 3.10 环境下注意 f-string 语法规范；定时任务中显式切换工作目录并使用绝对路径调用解释器。
