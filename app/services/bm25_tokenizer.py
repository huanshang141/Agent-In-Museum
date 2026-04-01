"""BM25中英文混合分词器.

参考实现: docs/reference/RAG使用指南.md
- 中文: 按字符分割（每个汉字作为一个token）
- 英文: 按单词分割（小写化）
- 自动移除标点符号
"""

from __future__ import annotations

import re
import unicodedata


class BM25Tokenizer:
    """BM25中英文混合分词器.

    分词规则:
    - 中文: "自然语言处理" -> ['自', '然', '语', '言', '处', '理']
    - 英文: "Machine Learning" -> ['machine', 'learning']
    - 混合: "Python编程" -> ['python', '编', '程']
    """

    # 匹配中文字符
    _CHINESE_CHAR = re.compile(r'[\u4e00-\u9fff]')
    # 匹配英文单词
    _ENGLISH_WORD = re.compile(r'[a-zA-Z]+')
    # 匹配数字
    _NUMBER = re.compile(r'\d+')
    # 标点符号
    _PUNCTUATION = re.compile(r'[^\w\u4e00-\u9fff]')

    def tokenize(self, text: str) -> list[str]:
        """分词入口.

        Args:
            text: 输入文本

        Returns:
            分词结果列表
        """
        if not text or not text.strip():
            return []

        # 标准化Unicode字符
        text = unicodedata.normalize('NFKC', text)

        tokens: list[str] = []
        i = 0
        while i < len(text):
            char = text[i]

            # 跳过空白字符和标点
            if char.isspace() or self._is_punctuation(char):
                i += 1
                continue

            # 中文字符: 每个字符作为独立token
            if self._is_chinese(char):
                tokens.append(char)
                i += 1
                continue

            # 英文单词: 提取完整单词并小写化
            if char.isalpha():
                word_start = i
                while i < len(text) and text[i].isalpha():
                    i += 1
                word = text[word_start:i].lower()
                if len(word) >= 2:  # 过滤单字母词
                    tokens.append(word)
                continue

            # 数字: 提取连续数字
            if char.isdigit():
                num_start = i
                while i < len(text) and text[i].isdigit():
                    i += 1
                num = text[num_start:i]
                if len(num) >= 1:
                    tokens.append(num)
                continue

            i += 1

        return tokens

    def _is_chinese(self, char: str) -> bool:
        """判断字符是否为中文字符."""
        return bool(self._CHINESE_CHAR.match(char))

    def _is_punctuation(self, char: str) -> bool:
        """判断字符是否为标点符号."""
        return bool(self._PUNCTUATION.match(char))

    def tokenize_batch(self, texts: list[str]) -> list[list[str]]:
        """批量分词.

        Args:
            texts: 文本列表

        Returns:
            分词结果列表
        """
        return [self.tokenize(text) for text in texts]


# 全局分词器实例
_tokenizer: BM25Tokenizer | None = None


def get_tokenizer() -> BM25Tokenizer:
    """获取全局分词器实例."""
    global _tokenizer
    if _tokenizer is None:
        _tokenizer = BM25Tokenizer()
    return _tokenizer


def tokenize(text: str) -> list[str]:
    """便捷分词函数."""
    return get_tokenizer().tokenize(text)


def tokenize_batch(texts: list[str]) -> list[list[str]]:
    """便捷批量分词函数."""
    return get_tokenizer().tokenize_batch(texts)
