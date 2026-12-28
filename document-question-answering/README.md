# Document Question Answering

**Question:** Can people ask a folder of documents a question and trust the answer?

**Data:** The project reports in this repository, split into passages by section. The test set has 48 questions: 32 the documents answer and 16 they do not.

## Method
1. Split each report by section and keep the title with every passage.
2. Compare three searches: keywords (BM25), meaning (LSA) and a blend.
3. Set a confidence floor on half of the questions, then test it on the other half. Below the floor, the service says the documents do not cover the question.
4. Serve answers with their sources through a small web service (FastAPI).
5. Allow any language model to write the answer from the passages. An answer that cites no source, or a source it was not given, is rejected.

## Results
- **Simple won.** Keyword search put the right document first for 94% of questions and in the top three for all of them. Blending in meaning-based search lowered this to 88% and 94%.
- **It answers most questions it should:** 14 of 16 on the held-out half.
- **Refusing is harder.** It turned away 5 of 8 questions the documents do not cover. Questions that share everyday words with the reports still get through.
- **Fast:** a few milliseconds per question, before any language model is added.

## Recommendations
- Use keyword search until a larger test shows that something more complex is better.
- Do not rely on a confidence score alone to refuse. Add the language model's own check and review what it lets through.

![Chart](outputs/chart.png)

## Limitations
- I wrote the questions, so real users will word things differently. The test set is small.
- The results above cover search and refusal. They do not measure answers written by a language model, which needs your own model address and key.

## Run
```bash
python document-question-answering/analysis.py
uvicorn --app-dir document-question-answering --factory service:app
# optional: LLM_URL, LLM_MODEL and LLM_KEY as environment variables
```
