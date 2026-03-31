"""Test script to verify LLM and embedding services are working."""

import asyncio
from app.config import get_settings
from app.providers.factory import build_llm_client, build_embedding_client
from app.services.embedding import embed_query, embed_texts


async def test_embedding():
    """Test Ollama embedding service."""
    settings = get_settings()
    print(f"\n{'=' * 60}")
    print("Testing Embedding Service (Ollama)")
    print(f"{'=' * 60}")
    print(f"Provider: {settings.embedding_provider}")
    print(f"Base URL: {settings.embedding_ollama_base_url}")
    print(f"Model: {settings.embedding_ollama_model}")

    try:
        # Test embed_query
        query = "这是一个测试文本"
        print(f"\nTesting embed_query with: '{query}'")
        embedding = await embed_query(query)
        print(f"✅ Success! Embedding dimension: {len(embedding)}")
        print(f"   First 5 values: {embedding[:5]}")

        # Test embed_texts
        texts = ["文本一", "文本二", "文本三"]
        print(f"\nTesting embed_texts with {len(texts)} texts")
        embeddings = await embed_texts(texts)
        print(f"✅ Success! Generated {len(embeddings)} embeddings")
        print(f"   Each embedding dimension: {len(embeddings[0])}")

        return True
    except Exception as e:
        print(f"❌ Failed: {e}")
        return False


async def test_llm():
    """Test OpenAI compatible LLM service."""
    settings = get_settings()
    print(f"\n{'=' * 60}")
    print("Testing LLM Service (OpenAI Compatible)")
    print(f"{'=' * 60}")
    print(f"Provider: {settings.llm_provider}")
    print(f"Base URL: {settings.llm_base_url}")
    print(f"Model: {settings.llm_model}")

    try:
        llm = build_llm_client(settings)
        prompt = "请用一句话介绍自己"
        print(f"\nTesting LLM with prompt: '{prompt}'")
        response = await llm.ainvoke(prompt)
        print(f"✅ Success! Response:")
        print(f"   {response.content[:200]}...")
        return True
    except Exception as e:
        print(f"❌ Failed: {e}")
        return False


async def main():
    """Run all tests."""
    print("\n" + "=" * 60)
    print("Testing LLM and Embedding Services")
    print("=" * 60)

    embedding_ok = await test_embedding()
    llm_ok = await test_llm()

    print(f"\n{'=' * 60}")
    print("Test Summary")
    print(f"{'=' * 60}")
    print(f"Embedding Service: {'✅ PASS' if embedding_ok else '❌ FAIL'}")
    print(f"LLM Service: {'✅ PASS' if llm_ok else '❌ FAIL'}")
    print(f"{'=' * 60}\n")

    return embedding_ok and llm_ok


if __name__ == "__main__":
    success = asyncio.run(main())
    exit(0 if success else 1)
