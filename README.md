# DealCheck AI

[![Tests](https://github.com/Zhang-Mingyang-SG/dealcheck-ai/actions/workflows/tests.yml/badge.svg)](https://github.com/Zhang-Mingyang-SG/dealcheck-ai/actions/workflows/tests.yml)

## Project Title and Description

**DealCheck AI** is a local web app that helps everyday shoppers check an advertisement or promotion before they buy. Paste the ad text (or upload or paste up to 3 screenshots) and it lists red flags, questions to ask the seller, a cautious verdict and a cost comparison against any number of alternatives.

## Problem Statement

Ads often hide the real cost: "was" prices nobody can verify, intro prices that jump later, delivery or cancellation fees in the small print. Most people do not have time to read every term or work out the true total.

DealCheck AI reads the ad for you, points out what is missing or suspicious, and does the money maths in plain code, so the numbers are exact and not guessed by an AI.

**How it works:** your input goes into a prompt with a system prompt, Gemini returns structured JSON, Pydantic validates it, a deterministic calculator (`calculator.py`) works out the totals, and the results are shown on the page. The system prompts live as named constants (`SYSTEM_PROMPT`, `FOLLOWUP_SYSTEM_PROMPT`) at the top of `app.py`.

## Technology Stack

- Python 3.10+
- Streamlit (web interface)
- google-genai (Gemini API client)
- Pydantic v2 (validates the AI's JSON)
- python-dotenv (loads the API key from `.env`)
- Gemini API (Google AI Studio free tier)
- pytest (tests, no network needed)

Project structure:

- `app.py`: prompts, Streamlit page, wiring
- `ai.py`: settings, Gemini calls, error handling
- `schema.py`: Pydantic models and validation
- `calculator.py`: purchase and subscription totals, comparison, break-even
- `inputs.py`: input checks (text length, image count, type, size)
- `tests/`: unit tests
- `samples/`: made-up example ads
- `.env.example`: template for your key

## Setup Instructions

You need Python 3.10 or newer and git.

1. Clone the repository and go into it:
   ```
   git clone <repository-url>
   cd dealcheck-ai
   ```
2. Create a virtual environment:
   ```
   python -m venv venv
   ```
3. Activate it:
   - Windows PowerShell: `venv\Scripts\Activate.ps1`
     - If PowerShell blocks the script, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned` first.
   - macOS / Linux: `source venv/bin/activate`
4. Install the dependencies:
   ```
   pip install -r requirements.txt
   ```
5. Get a free Gemini API key at https://aistudio.google.com (Google AI Studio, no credit card needed).
6. Copy the example settings file, then open `.env` and replace `your-key-here` with your key:
   - Windows: `copy .env.example .env`
   - macOS / Linux: `cp .env.example .env`

   `GOOGLE_API_KEY` also works if you already use that name.

   `GEMINI_MODEL` in `.env` sets the model. If it is no longer available on the free tier, put a current Flash model name from AI Studio there. If that model is busy, over its free quota or takes more than 30 seconds, the app tries `GEMINI_FALLBACK_MODEL` (default `gemini-3.5-flash-lite`) once and says so on the page; set it blank to turn this off.
7. Start the app (it opens in your browser at http://localhost:8501):
   ```
   streamlit run app.py
   ```
8. Optional: run the tests:
   ```
   python -m pytest
   ```

Your key stays in `.env`, which is never committed to git.

## Usage Examples

The AI wording varies from run to run, so the "typical output" below is illustrative, not a recording. The calculator figures are exact because plain code computes them.

**Example 1: sofa deal** (`samples/sofa.txt`)

- Input: paste the sofa ad ("originally $2,999, now only $1,799, free delivery and installation"). Open "Compare with other offers", and in the table enter price 1650 and delivery / installation 200 (double-click a cell to edit it). Blank fees and extra costs count as 0, and the Cost & alternatives tab says so.
- Calculator: the alternative totals $1,850. The deal is $51 cheaper (difference -$51), and the break-even point is $1,850.
- Typical AI output: flags the original price as unverified, notes that "terms and conditions apply" and "limited time" are vague, and suggests asking about delivery restrictions and what the free installation covers.

**Example 2: streaming subscription** (`samples/streaming_subscription.txt`)

- Input: paste the ExampleFlix Premium (fictional) ad, choose Subscription, set months to 12 (intro price $1 for 3 months, then $29.98 per month).
- Calculator: 3 x $1 + 9 x $29.98 = **$272.82** over 12 months.
- Typical AI output: points out the price jump after the intro period and the automatic monthly renewal, and suggests asking how to cancel and whether there is a minimum term.

More samples (a screenshot, a prompt-injection ad, an ad with no price) are described in `samples/README.md`.

## Known Limitations

- Market estimates from the AI are indicative only. They are not live prices.
- On Gemini's free tier, Google may use submitted content to improve its products. Do not upload personal information.
- Screenshots with small text may be misread. Check the extracted details.
- A deal and an alternative in different currencies are not converted, so they cannot be compared.
- The AI can be wrong. Treat the verdict as a prompt to check things, not as advice.

## Future Improvements

- Live price research, so estimates use current prices.
- More calculators, such as rentals and travel.
