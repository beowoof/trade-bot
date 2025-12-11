# Agent TODO

## Technical

- Python w/ FastAPI
- Langchain
- ollama locally hosted models
- Chosen llm should be small (<8 billion), fast, quantized, M3 Mac optimised and suitable for analysing financial data to produce recommendations

## Functional

1. When the agent starts up, it subscribes to redis streaming for the results
2. When a client connects to the 