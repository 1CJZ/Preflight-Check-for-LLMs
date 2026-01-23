🎯 Prompt Harmonizer - Multi-Goal Conflict Resolver

https://img.shields.io/badge/python-3.8+-blue.svg
https://img.shields.io/badge/license-MIT-green.svg
https://img.shields.io/badge/status-stable-brightgreen
https://img.shields.io/badge/open--source-yes-brightgreen

About

Prompt Harmonizer is a multi-goal conflict resolver that helps you make clear decisions when facing contradictory objectives.

Whether you're:

· Giving complex instructions to AI ("I need it high-quality, fast, and cheap")
· Planning your study schedule ("deep focus on hard problems, broad review, and enough sleep")
· Making product decisions ("feature-rich, simple interface, quick to launch")

This tool identifies conflicting goals, clarifies priorities, and generates actionable coordination plans. It started from AI prompt optimization but works for any multi-objective decision.

✨ Key Features

· Smart Analysis: Automatically identifies goals like "fast", "high-quality", or "cheap" from your requests
· Conflict Detection: Shows when goals clash (like trying to be both fast and perfect)
· Universal Framework: Solves "multiple conflicting objectives" in ANY domain - not just AI prompts
· User Preference Learning: Remembers your choices using a local SQLite database
· Flexible Interaction: Supports "skip this time", session preferences, and permanent settings
· Actionable Plans: Generates step-by-step strategies to resolve conflicts
· Complete CLI: Full command-line interface with history, statistics, and user management

🚀 Quick Start

Prerequisites

· Python 3.8 or higher
· No extra libraries needed

Installation & Running

```bash
# 1. Get the code
git clone https://github.com/1C_/Preflight-Check-for-LLMs.git

# 2. Go to the project folder
cd Preflight-Check-for-LLMs

# 3. Run it
python multi_objective_coordinator.py
```

📖 Usage Examples

Example 1: AI Request Analysis

```bash
[user]> "I need a high-quality report, but make it fast and cheap."

# The tool will:
# - Identify constraints: "high-quality", "fast", "cheap"
# - Detect conflicts: "time vs. quality", "cost vs. features"
# - Generate a coordination plan with priorities
```

Example 2: Study Planning

```bash
[user]> "Need deep focus on hard problems, broad subject review, and 8 hours sleep daily"
# Analyzes study goal conflicts and creates a balanced schedule
```

Example 3: Skip Questions Mode

```bash
[user]> "Don't ask questions, just give me a secure and simple solution."
# Automatically skips confirmation questions and generates a plan
```

Example 4: View Statistics

```bash
[user]> stats
# Shows session count, skip rates, and average processing time
```

🎮 Interactive Commands

Command Description
help Show all available commands
exit Exit the program
user <id> Switch to a different user
skip always Always skip questions
skip never Never skip questions (always ask)
history [n] Show last n sessions (default: 5)

📁 Project Structure

```
Preflight-Check-for-LLMs/
├── multi_objective_coordinator.py  # Main program
├── README.md                       # This documentation
├── LICENSE                         # MIT License
└── .gitignore                     # Git ignore rules
```

🛠️ How It Works

The tool is built as a universal multi-objective coordination framework:

1. Pattern Matcher: Identifies constraints in your text using keyword matching
2. Conflict Detector: Finds conflicting goals based on known trade-off patterns
3. User Preference Manager: Stores your preferences in a local database
4. Strategy Engine: Determines the best approach to resolve conflicts
5. Plan Generator: Creates actionable coordination plans

What Happens Under the Hood?

· Creates a data/ folder to store your preferences and session history
· Uses LRU caching for faster pattern matching
· Supports synonyms (e.g., "fast" = "quick", "rapid", "speedy")
· Configurable similarity thresholds for constraint matching
· Generic architecture that can be extended to new domains

🤝 Contributing

Found a bug? Have an idea to make it better? Great!

1. Fork the repository
2. Create a branch for your changes (git checkout -b feature/AmazingFeature)
3. Commit your changes (git commit -m 'Add some AmazingFeature')
4. Push to the branch (git push origin feature/AmazingFeature)
5. Open a Pull Request

📄 License

This project is shared under the MIT License - see the LICENSE file for details.

🙏 Acknowledgments

· Inspired by the challenges of multi-objective decision making
· Originally developed for AI prompt optimization, now a universal framework
· Built with Python's powerful standard library
· Thanks to all who provide feedback and contributions

---

💡 Tips for Best Results

1. Be specific: The more detailed your request, the better the analysis
2. Use natural language: Write as you would normally describe a problem
3. Try different phrasings: The tool recognizes synonyms and related terms
4. Check your preferences: Use skip always or skip never based on your workflow
5. Think beyond AI: Remember this framework works for study plans, project decisions, resource allocation, and more

🔍 Example Output

```
Enhanced Multi-Objective Request Coordinator v3.2.0
Initializing...

============================================================
[default_user]> I need it fast, high-quality, and cheap
Analyzing...

✅ Analysis Complete
============================================================
Session ID: session_1705951234_abc123
Processing time: 45.23ms

📋 Identified 3 constraints:
  - fast: unspecified value (SHOULD_HAVE)
  - high-quality: unspecified value (SHOULD_HAVE)
  - cheap: unspecified value (NICE_TO_HAVE)

⚠️  Detected 2 conflicts:
  - Time vs. Quality conflict (severity: 0.75)
  - Cost vs. Features conflict (severity: 0.65)

🎯 Resolution Strategy: Prioritize first objective
📝 Detailed coordination plan follows...
```

---

⭐ If this tool helps you, please give it a star!

🐛 Found an issue or have a suggestion? Feel free to open an Issue or Pull Request
