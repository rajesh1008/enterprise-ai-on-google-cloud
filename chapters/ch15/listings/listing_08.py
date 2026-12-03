tool = types.Tool(retrieval=types.Retrieval(
    vertex_ai_search=types.VertexAISearch(
        datastore=("projects/PROJECT/locations/eu/collections/default_collection/"
                   "dataStores/halcyon-policy"))))
response = client.models.generate_content(
    model="gemini-3.1-flash-lite",
    contents="According to Halcyon's lending policy documents, over what amount "
             "does an overdraft increase need an affordability check?",
    config=types.GenerateContentConfig(temperature=0, tools=[tool]))
