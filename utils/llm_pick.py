from langchain_google_genai import ChatGoogleGenerativeAI
from dotenv import load_dotenv

load_dotenv()


def pick_llm(level: str):
    """
    Picks the appropriate LLM based on the level of the question.

    Args:
        level (str): The level of the question, can be "low", "medium",
                     "high", or "gemini".

    Returns:
        ChatGoogleGenerativeAI: The LLM instance to be used.
    """

    if level.lower() == "low":
        llm = ChatGoogleGenerativeAI(
            model="gemini-3.5-flash-lite",
            temperature=0
        )

    elif level.lower() == "medium":
        llm = ChatGoogleGenerativeAI(
            model="gemini-3.5-flash-lite",
            temperature=0
        )

    elif level.lower() == "high":
        llm = ChatGoogleGenerativeAI(
            model="gemini-3.5-flash-lite",
            temperature=0
        )

    elif level.lower() == "gemini":
        llm = ChatGoogleGenerativeAI(
            model="gemini-3.5-flash-lite",
            temperature=0
        )

    else:
        raise ValueError(f"Unsupported level: {level}")

    return llm


def to_text(content) -> str:
    """Convert LLM message content (str or list of parts) into plain text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict) and part.get("type") == "text":
                parts.append(part.get("text", ""))
        return "".join(parts)
    return str(content)


if __name__ == "__main__":
    llm_obj = pick_llm("low")
    print(to_text(llm_obj.invoke("What is the capital of France?").content))