"""BM25中英文混合分词器（使用jieba）.

使用jieba进行中文分词，支持精确模式和自定义词典。
- 中文: 使用jieba精确模式分词
- 英文: 按单词分割（小写化）
- 数字: 提取连续数字

jieba文档: https://github.com/fxsjy/jieba
"""

from __future__ import annotations

import re
import unicodedata

import jieba


class BM25Tokenizer:
    """BM25中英文混合分词器（jieba版）.

    分词规则:
    - 中文: 使用jieba精确模式
        "自然语言处理" -> ['自然语言', '处理']
        "四羊方尊" -> ['四羊方尊']
    - 英文: 按单词分割（小写化）
        "Machine Learning" -> ['machine', 'learning']
    - 混合: "Python编程" -> ['python', '编程']
    """

    # 匹配中文字符范围
    _CHINESE_CHAR = re.compile(r'[\u4e00-\u9fff]')
    # 匹配英文单词
    _ENGLISH_WORD = re.compile(r'[a-zA-Z]+')
    # 匹配数字
    _NUMBER = re.compile(r'\d+')
    # 匹配标点符号（保留中英文常见标点）
    _PUNCTUATION = re.compile(r'[^\w\u4e00-\u9fff\s]')

    def __init__(self) -> None:
        """初始化分词器，预加载jieba词典."""
        # 预加载jieba词典，提升首次分词速度
        jieba.initialize()

    def tokenize(self, text: str, mode: str = "precise") -> list[str]:
        """分词入口.

        使用jieba进行中文分词，支持精确模式和全模式。

        Args:
            text: 输入文本
            mode: 分词模式，"precise" (精确模式) 或 "full" (全模式)

        Returns:
            分词结果列表
        """
        if not text or not text.strip():
            return []

        # 标准化Unicode字符
        text = unicodedata.normalize('NFKC', text)

        tokens: list[str] = []
        segments = self._segment_text(text)

        # 根据模式选择jieba参数
        cut_all = mode == "full"

        for seg_type, segment in segments:
            if seg_type == 'chinese':
                # 中文段落使用jieba分词
                seg_list = jieba.cut(segment, cut_all=cut_all, HMM=True)
                for word in seg_list:
                    word = word.strip()
                    if word and not word.isspace():
                        tokens.append(word)
            elif seg_type == 'english':
                # 英文段落提取单词
                words = self._extract_english_words(segment)
                tokens.extend(words)
            elif seg_type == 'number':
                # 数字段落
                tokens.append(segment)

        return tokens

    def _segment_text(self, text: str) -> list[tuple[str, str]]:
        """将文本分割为中/英/数段落.

        Args:
            text: 输入文本

        Returns:
            段落类型和内容列表
        """
        segments: list[tuple[str, str]] = []
        i = 0
        n = len(text)

        while i < n:
            char = text[i]

            # 跳过空白字符
            if char.isspace():
                i += 1
                continue

            # 中文字符段落
            if self._is_chinese(char):
                chinese_start = i
                while i < n and self._is_chinese(text[i]):
                    i += 1
                segments.append(('chinese', text[chinese_start:i]))
                continue

            # 英文字符段落
            if char.isalpha():
                english_start = i
                while i < n and text[i].isalpha():
                    i += 1
                segments.append(('english', text[english_start:i]))
                continue

            # 数字段落
            if char.isdigit():
                num_start = i
                while i < n and text[i].isdigit():
                    i += 1
                segments.append(('number', text[num_start:i]))
                continue

            # 其他字符（标点等）跳过
            i += 1

        return segments

    def _extract_english_words(self, text: str) -> list[str]:
        """从英文段落中提取单词.

        Args:
            text: 英文文本

        Returns:
            小写单词列表（过滤单字母）
        """
        words = []
        for match in self._ENGLISH_WORD.finditer(text):
            word = match.group().lower()
            if len(word) >= 2:  # 过滤单字母
                words.append(word)
        return words

    def _is_chinese(self, char: str) -> bool:
        """判断字符是否为中文字符."""
        return bool(self._CHINESE_CHAR.match(char))

    def add_custom_word(self, word: str, freq: int = 1000) -> None:
        """添加自定义词汇.

        用于添加专业术语、专有名词等。

        Args:
            word: 词汇
            freq: 词频（越高优先级越高）
        """
        jieba.add_word(word, freq=freq)

    def load_custom_dict(self, dict_path: str) -> None:
        """加载自定义词典文件.

        词典格式:
            词汇 词频 词性
            四羊方尊 1000 nz
            司母戊鼎 1000 nz

        Args:
            dict_path: 词典文件路径
        """
        jieba.load_userdict(dict_path)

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


def tokenize(text: str, mode: str = "precise") -> list[str]:
    """便捷分词函数.

    Args:
        text: 输入文本
        mode: 分词模式，"precise" (精确模式) 或 "full" (全模式)

    Returns:
        分词结果列表
    """
    return get_tokenizer().tokenize(text, mode=mode)


def tokenize_batch(texts: list[str]) -> list[list[str]]:
    """便捷批量分词函数."""
    return get_tokenizer().tokenize_batch(texts)


def add_custom_word(word: str, freq: int = 1000) -> None:
    """添加自定义词汇到全局分词器."""
    get_tokenizer().add_custom_word(word, freq)


def load_custom_dict(dict_path: str) -> None:
    """加载自定义词典到全局分词器."""
    get_tokenizer().load_custom_dict(dict_path)
