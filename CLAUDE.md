# Claude Context Management Rules

## Key Guidelines

1. **Prevent Context Bloat**: The model should avoid excessively growing its context during extended conversations
2. **Set Clear Boundaries**: Explicitly instruct the model to keep responses concise or limit input length
3. **Monitor Context Usage**: Track token usage when possible to detect approaching limits
4. **End Conversations Deliberately**: Periodically close sessions to reset context, especially with long-running chats.
The context limit is set to 64000 tokens.
5. **Break Complex Tasks**: Divide large queries into smaller segments to reduce context buildup

## Implementation Strategies

- Use explicit prompts like "Keep your response under X tokens" or "Summarize briefly"
- For very long inputs, consider using external tools for preprocessing before sending to Claude
- Divide complex tasks into smaller, manageable pieces
- Regularly reset conversation contexts when dealing with extended interactions