from app.models.run import SearchResult


def build_prompt(user_input: str, search_results: list[SearchResult]) -> tuple[str, str]:
    references = "，".join(result["description"] for result in search_results)
    prompt = f"{user_input}\n画面参考：{references}。"
    explanation = f"保留原始主题，并结合 {len(search_results)} 条参考补充构图、光线和细节。"
    return prompt, explanation
