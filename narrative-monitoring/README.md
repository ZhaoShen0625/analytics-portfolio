# Narrative Monitoring: Coordinated Posting and Coding Reliability

**Question:** In a public debate online, which posts look coordinated rather than organic, and how far can manual coding be trusted?

**Data:** 8,353 simulated posts from 3,011 invented accounts over three weeks, about a fictional city bus-lane consultation. No real people, accounts or posts are used.

## Method
1. Measure how similar posts are (TF-IDF, cosine similarity).
2. Link near-identical posts by different accounts within 30 minutes and group them into bursts.
3. Flag accounts only when they join bursts more than once, so that people sharing a news headline are not caught.
4. Compare with a simple rule that flags any repeated text.
5. Have two simulated coders label 400 posts, measure agreement (Cohen's kappa), revise the codebook and measure again.

## Results
- **Detection:** 497 posts from 91 accounts flagged, with 98% precision and 100% recall. The simple rule had 64% precision because it also caught ordinary headline sharing.
- **Scale:** 3% of accounts produced 6% of posts.
- **Effect on the debate:** without the flagged posts, the cost narrative falls from 31.7% to 30.2% of posts, so coordination changed the picture only slightly.
- **Coding:** agreement rose from a kappa of 0.73 to 0.84 after clarifying the two categories coders confused most (trade and process).

## Recommendations
- Report the share of posts and the effect on narratives together, so that coordination is not overstated.
- Have a person review every flagged group before describing it as coordinated.
- Publish the codebook and agreement score with any findings.

![Chart](outputs/chart.png)

## Limitations
- All data is simulated with a fixed seed, so the results show the method, not real market facts.
- Real coordination is harder to find: actors reword text and spread out their timing, so real accuracy would be lower.
- Coordinated posting is not proof of deception. Campaign groups also organise openly.

## Run
```bash
python narrative-monitoring/analysis.py
```
