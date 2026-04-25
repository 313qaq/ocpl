"""
L2 Watermark Injector — 独立注入模块
======================================

提供更细粒度的注入控制和模型加载管理。
"""

import torch
from typing import Optional, Dict, Any
from transformers import AutoModelForCausalLM, AutoTokenizer


class ModelWithWatermark:
    """
    加载模型并绑定水印注入器的完整包装类.

    管理 model + tokenizer + watermark processor 的生命周期。

    用法::

        mwm = ModelWithWatermark.load(
            model_name="deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B",
            identity=identity,
            config=config,
        )

        # 生成带水印文本
        output = mwm.generate("今天天气不错，")
        print(output)
    """

    def __init__(
        self,
        model: AutoModelForCausalLM,
        tokenizer: AutoTokenizer,
        injector,  # L2Injector 实例
        device: str,
    ):
        self.model = model
        self.tokenizer = tokenizer
        self.injector = injector
        self.device = device

    @classmethod
    def load(
        cls,
        model_name: str,
        identity,
        config=None,
        device: str = "auto",
        cache_dir: Optional[str] = None,
    ) -> "ModelWithWatermark":
        """
        从 HuggingFace Hub 或本地路径加载模型并初始化水印.

        Args:
            model_name: 模型名称或本地路径
            identity: OCPL Identity 实例
            config: OCPLConfig 或 WatermarkConfig
            device: 推理设备
            cache_dir: 模型缓存目录
        """
        from ..config import ModelConfig, OCPLConfig

        ocpl_config = config if isinstance(config, OCPLConfig) else None
        model_config = (
            config.model if ocpl_config
            else (config if isinstance(config, ModelConfig) else ModelConfig())
        )
        wm_config = (
            config.watermark if ocpl_config
            else __import__("..config", fromlist=["WatermarkConfig"]).WatermarkConfig()
        )

        # 自动检测设备
        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"

        print(f"[OCPL] Loading model: {model_name}")
        print(f"[OCPL] Device: {device}")

        tokenizer = AutoTokenizer.from_pretrained(
            model_name,
            trust_remote_code=True,
            cache_dir=cache_dir,
        )
        tokenizer.pad_token = tokenizer.eos_token  # 确保有 pad token

        model = AutoModelForCausalLM.from_pretrained(
            model_name,
            torch_dtype=torch.float16 if device != "cpu" and model_config.precision == "fp16" else "auto",
            trust_remote_code=True,
            cache_dir=cache_dir,
            device_map=device if device != "cpu" else None,
            low_cpu_mem_usage=True,
        )

        if device == "cpu":
            model = model.to(device)

        # 初始化注入器
        from . import L2Injector
        injector = L2Injector(identity=identity, config=wm_config, tokenizer=tokenizer)

        print(f"[OCPL] Model loaded. Identity: {identity.id_short}")
        return cls(model=model, tokenizer=tokenizer, injector=injector, device=device)

    def generate(
        self,
        prompt: str,
        max_new_tokens: int = 256,
        temperature: float = 1.0,
        top_p: float = 0.9,
        do_sample: bool = True,
        **kwargs,
    ) -> str:
        """
        生成带水印的文本.

        Args:
            prompt: 输入提示
            max_new_tokens: 最大生成长度
            temperature: 温度参数
            top_p: nucleus sampling 参数
            do_sample: 是否采样
            **kwargs: 其他 generate() 参数

        Returns:
            生成的文本（不含 prompt）
        """
        # 获取水印处理器
        wm_processor = self.injector.get_logits_processor(self.tokenizer)

        inputs = self.tokenizer(prompt, return_tensors="pt").to(self.device)

        with torch.no_grad():
            output_ids = self.model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                temperature=temperature,
                top_p=top_p,
                do_sample=do_sample,
                logits_processor=[wm_processor],
                pad_token_id=self.tokenizer.eos_token_id,
                **kwargs,
            )

        generated = output_ids[0][inputs["input_ids"].shape[-1]:]
        return self.tokenizer.decode(generated, skip_special_tokens=True)
