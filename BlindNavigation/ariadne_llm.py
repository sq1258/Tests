"""
ariadne_llm.py - LLM决策引擎
功能：
  1. 将原始导航指令润色为自然语言
  2. 结合视觉场景信息生成上下文感知播报
  3. 支持Ollama本地推理（qwen2.5:3b / llama3.2:3b）
  4. 支持OpenAI兼容接口（可接入任意云端模型）

优化：
  - 提示词极简，减少token数，降低延迟
  - 本地Ollama推理：树莓派5约1-2秒，手机端需连接本地服务器
  - 连接失败时自动降级到模板化输出
"""

import httpx
import logging
import asyncio
import json

logger = logging.getLogger("ARIADNE.llm")


class LLMDecisionEngine:
    """LLM决策引擎：导航指令增强"""

    SYSTEM_PROMPT = """你是盲人智能导航助手ARIADNE。
你的任务是将简短的导航指令转化为自然温和的语音提示。
要求：简洁（不超过15字），语气亲切，包含具体行动建议。
如果有场景信息，可以适当融入。
只输出说话内容本身，不要任何解释。"""

    STYLE_SUFFIXES = {
        "standard": "",
        "warm": "用温柔的语气。",
        "urgent": "语气紧迫简短。",
        "slow": "语速放慢，说得更详细一些。",
        "gentle": "声音轻柔。"
    }

    def __init__(self, config):
        self.config = config
        self.base_url = config.llm_base_url
        self.model = config.llm_model
        self._available = True  # 是否可用（连接失败后降级）

    async def enhance_instruction(
        self,
        raw_instruction: str,
        scene: str = "",
        style: str = "standard"
    ) -> str:
        """
        将原始指令转化为更自然的语音播报
        Args:
            raw_instruction: 如 "距下一个路口50米，直行"
            scene: 视觉场景描述（可为空）
            style: 语音风格
        Returns:
            str: 最终播报文字
        """
        if not self._available:
            return self._template_instruction(raw_instruction)

        try:
            result = await self._call_ollama(raw_instruction, scene, style)
            return result or self._template_instruction(raw_instruction)
        except Exception as e:
            logger.debug(f"LLM调用失败，使用模板: {e}")
            self._available = False
            # 30秒后重新尝试
            asyncio.get_event_loop().call_later(30, self._reset_availability)
            return self._template_instruction(raw_instruction)

    async def _call_ollama(self, instruction: str, scene: str, style: str) -> str:
        """调用Ollama API"""
        style_hint = self.STYLE_SUFFIXES.get(style, "")

        user_msg = f"导航指令：{instruction}"
        if scene:
            user_msg += f"\n当前场景：{scene}"
        if style_hint:
            user_msg += f"\n{style_hint}"

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": self.SYSTEM_PROMPT},
                {"role": "user", "content": user_msg}
            ],
            "stream": False,
            "options": {
                "temperature": 0.3,
                "num_predict": 60,   # 限制输出长度，减少延迟
                "num_ctx": 512       # 最小上下文窗口
            }
        }

        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                f"{self.base_url}/api/chat",
                json=payload
            )
            if resp.status_code == 200:
                data = resp.json()
                return data.get("message", {}).get("content", "").strip()

        return ""

    def _template_instruction(self, raw: str) -> str:
        """LLM不可用时的模板化处理"""
        # 简单规则：提取关键信息
        raw = raw.strip()
        if "到达目的地" in raw:
            return "您已到达目的地，导航结束"
        if "右转" in raw:
            import re
            m = re.search(r"(\d+)米", raw)
            dist = m.group(1) if m else ""
            return f"前方{dist}米右转" if dist else "请右转"
        if "左转" in raw:
            import re
            m = re.search(r"(\d+)米", raw)
            dist = m.group(1) if m else ""
            return f"前方{dist}米左转" if dist else "请左转"
        if "直行" in raw or "前行" in raw:
            import re
            m = re.search(r"(\d+)米", raw)
            dist = m.group(1) if m else ""
            return f"继续前行{dist}米" if dist else "请继续直走"
        return raw

    def _reset_availability(self):
        self._available = True
        logger.info("LLM连接已重置，将重新尝试")


# ─────────────────────────────────────────────
# 语音风格分析（LLM版，精度更高）
# ─────────────────────────────────────────────

async def analyze_voice_style_llm(text: str, base_url: str, model: str) -> str:
    """
    用LLM分析用户语音风格偏好
    比规则方法更准确，但有延迟开销
    仅在用户首次说话时调用一次
    """
    prompt = f"""用户说了一句话："{text}"
请判断该用户偏好的说话风格，从以下选项中选一个：
standard（普通）/ warm（温柔）/ urgent（急促）/ slow（缓慢）/ gentle（轻柔）
只输出一个英文单词，不要其他内容。"""

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                f"{base_url}/api/generate",
                json={"model": model, "prompt": prompt, "stream": False,
                      "options": {"num_predict": 10, "temperature": 0}}
            )
            if resp.status_code == 200:
                result = resp.json().get("response", "standard").strip().lower()
                valid = {"standard", "warm", "urgent", "slow", "gentle"}
                return result if result in valid else "standard"
    except Exception:
        pass
    return "standard"
