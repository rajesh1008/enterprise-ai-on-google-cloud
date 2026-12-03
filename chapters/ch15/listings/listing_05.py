from google.genai import types

config = types.GenerateContentConfig(
    temperature=0,
    tools=[types.Tool(google_search=types.GoogleSearch())],
)
response = client.models.generate_content(model="gemini-3.1-flash-lite",
                                          contents=prompt, config=config)
meta = response.candidates[0].grounding_metadata
print(meta.web_search_queries)        # what the model sent to Search
