
def __load_bedrock_model(model_config, chat):
    from langchain_aws import ChatBedrock, BedrockLLM
    if chat:
        _llm = ChatBedrock(**model_config)
    else:
        _llm = BedrockLLM(**model_config)
    return _llm

def __load_groq_model(model_config, chat):
    from langchain_groq import ChatGroq
    return ChatGroq(**model_config)

def __load_ollama_model(model_config, chat):
    from langchain_ollama import ChatOllama
    return ChatOllama(**model_config)

def __load_mistral_model(model_config, chat):
    from langchain_mistralai import ChatMistralAI
    return ChatMistralAI(**model_config)

def load_llm_model(provider, model_config, chat=False):
    if provider == "bedrock":
        _llm = __load_bedrock_model(model_config, chat)
    elif provider == "groq":
        _llm = __load_groq_model(model_config, chat)
    elif provider == "ollama":
        _llm = __load_ollama_model(model_config, chat)
    elif provider == "mistral":
        _llm = __load_mistral_model(model_config, chat)
    else:
        _llm = None
    return _llm
