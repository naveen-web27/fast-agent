import config as c


def session_1():
    return [
        dict(type="section", kicker="Session 1", title="Setup and planning",
             subtitle="Install the tools and turn your idea into requirements"),

        dict(type="cards", title="Session 1 agenda", columns=3, cards=[
            ("1. Tools overview", "What each tool does and why we need it"),
            ("2. Install & configure", "VS Code, Git, Python, and an AI agent"),
            ("3. Check setup", "Run commands to confirm everything works"),
            ("4. GitHub account", "Create and connect your account"),
            ("5. Idea → requirements", "Fill in the requirements worksheet"),
            ("6. Homework", "Finish setup and choose a project"),
        ]),

        dict(type="table", title="Install the tools", col_widths=[1, 1.5, 2], size=16,
             headers=["Tool", "Download", "Notes"], rows=[
                ["VS Code", "code.visualstudio.com", "Free code editor"],
                ["Git", "git-scm.com", "Mac: can also run  xcode-select --install"],
                ["Python 3.12+", "python.org/downloads", "Windows: tick “Add python.exe to PATH”"],
                ["GitHub account", "github.com", "Free account; use a professional username"],
                ["AI agent", "VS Code Extensions", "e.g. GitHub Copilot; check plan limits"],
             ], notes="Share the setup guide before the session. Help anyone stuck during the break or after."),

        dict(type="code", title="Check your setup", code="""
# Open Terminal (Mac) or Command Prompt / PowerShell (Windows)

git --version
python3 --version      # Mac / Linux
python --version       # Windows

# Tell Git who you are (use your GitHub email)
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
git config --global init.defaultBranch main
""", caption="Each command should print a version number or finish without errors.",
             notes="Ask everyone to paste their version output in chat. Troubleshoot PATH issues on Windows."),

        dict(type="bullets", title="Set up the AI agent in VS Code", items=[
            "Open VS Code → **Extensions** → install your AI assistant (e.g. **GitHub Copilot**)",
            "**Sign in** with your GitHub account when asked",
            "Open the **chat panel** and try: “Explain what VS Code is in 3 lines”",
            "Use **agent mode** so it can create and edit files in your folder",
            "Check your plan's **usage limits** and pricing",
            "-- Never paste passwords, API keys, or private customer data",
        ], notes="Features and plan names change over time. Show the current UI on your screen."),

        dict(type="table", title="Hands-on: Requirements worksheet", col_widths=[1, 2], headers=["Question", "Your answer"],
             rows=[
                ["What problem am I solving?", ""],
                ["Who will use it?", ""],
                ["Inputs (what users enter)", ""],
                ["Outputs (what users see)", ""],
                ["Must-have features (max 3)", ""],
                ["Nice-to-have (later)", ""],
             ], notes="Give 10 minutes. Ask 2–3 participants to share. Keep first projects small."),

        dict(type="bullets", title="Session 1 homework", items=[
            "Finish installing and checking all tools",
            "Complete your **requirements worksheet**",
            "Create an empty project folder and open it in VS Code",
            "Send your project idea in the group for feedback",
        ]),
    ]


def session_2():
    return [
        dict(type="section", kicker="Session 2", title="Build with AI",
             subtitle="Prompting, reviewing, and debugging"),

        dict(type="bullets", title="How AI coding agents work", items=[
            "The agent reads your **prompt + the files you share** (its context)",
            "It **plans**, then **creates or edits files**",
            "Everything it reads and writes uses **tokens**",
            "More context is not always better—**relevant** context is",
            "It can be wrong: **you review, test, and decide**",
        ]),

        dict(type="steps", title="The build loop", steps=[
            ("Plan", "Ask for a short plan first"),
            ("Build", "One feature only"),
            ("Review", "Read what changed"),
            ("Test", "Try it in the browser"),
            ("Fix", "Precise bug report"),
            ("Save", "Git commit"),
        ], caption="Repeat for each feature"),

        dict(type="code", title="Hands-on: Plan first", size=16, code="""
I want to build a simple expense tracker for a small shop owner.

Inputs: date, description, category (Rent, Stock, Salary,
Utilities, Other), amount in rupees.
Outputs: a list of expenses, the total, and the total per category.

Constraints:
- A single index.html file with HTML, CSS, and JavaScript
- No frameworks or server; mobile-friendly

Before writing code, give me a short plan with 3 to 5 steps.
""", caption="Participants can use their own idea instead."),

        dict(type="code", title="Hands-on: Build one feature at a time", size=17, code="""
Follow the plan. Build only the first version:
- A form to add an expense
- A list showing added expenses
- The total amount
Validate that the description is not empty and the amount is > 0.

--- after testing ---

Now add: a delete button, saving with localStorage,
and a total for each category. Don't change the design unnecessarily.
"""),

        dict(type="compare", title="Debugging: report bugs precisely",
             left_title="Vague", left_items=[
                 "“It's not working.”",
                 "“Fix everything.”",
                 "Pasting the whole project",
             ],
             right_title="Precise", right_items=[
                 "**What I did:** entered 0 as amount",
                 "**Expected:** an error message",
                 "**Actual:** the expense was added",
                 "**Ask:** “Fix only this issue.”",
                 "Include the exact error message",
             ]),

        dict(type="bullets", title="Review AI changes before accepting", items=[
            "Which **files** changed? Were unexpected files touched?",
            "Ask: “**Explain this change in simple words**”",
            "Does the app still do **everything it did before**?",
            "Look for hard-coded **secrets or personal data**",
            "If it broke things: **undo** and try a smaller prompt",
        ]),

        dict(type="bullets", title="Session 2 homework", items=[
            "Build the **first working version** of your project",
            "Test with normal, empty, and wrong inputs",
            "Write down any bugs you couldn't fix",
        ]),
    ]


def session_3():
    return [
        dict(type="section", kicker="Session 3", title="Test and publish",
             subtitle="Git, GitHub, GitHub Pages, and data options"),

        dict(type="bullets", title="Testing checklist", items=[
            "**Happy path:** the normal use works correctly",
            "**Bad input:** empty, zero, negative, very long text",
            "**Refresh:** is data kept when it should be?",
            "**Mobile:** use browser developer tools to check small screens",
            "**Someone else tries it:** watch where they get confused",
        ]),

        dict(type="code", title="Git basics: save versions", code="""
git init                      # start tracking this folder (once)
git status                    # see what changed
git add .                     # stage all changes
git commit -m "Add expense form"   # save a version
git log --oneline             # see history
""", caption="Tip: commit after every working feature—then mistakes are easy to undo."),

        dict(type="steps", title="Publish with GitHub Pages", steps=[
            ("Publish", "VS Code: Source Control → Publish to GitHub (public repo)"),
            ("Settings", "On GitHub: repo → Settings → Pages"),
            ("Source", "Deploy from a branch → main → / (root)"),
            ("Save", "Wait a minute or two for the build"),
            ("Share", "username.github.io/repo-name"),
        ], caption="Your index.html must be in the root of the repository",
           notes="GitHub Pages availability for private repositories depends on the GitHub plan. Use a public repo "
                 "for this exercise and never put secrets in it."),

        dict(type="table", title="Where should the data live?", col_widths=[1.2, 1.6, 1.6], size=16,
             headers=["Option", "Good for", "Watch out for"], rows=[
                ["Browser storage", "Personal tools on one device", "Lost if browser data is cleared"],
                ["Google Sheets", "Small teams, simple shared data", "Sharing permissions"],
                ["Supabase", "Login and multi-user apps", "Row-level security rules required"],
                ["Backend + database", "Custom business logic", "Hosting, security, and cost"],
             ]),

        dict(type="bullets", title="Security basics", items=[
            "**Anything in frontend code is public**—never put secret keys there",
            "Don't commit passwords or API keys to GitHub",
            "Use **environment variables** on servers for secrets",
            "Collect only the personal data you really need",
            "With Supabase: enable **row-level security** before real users",
        ]),

        dict(type="bullets", title="Session 3 homework", items=[
            "Publish your project and share the link in the group",
            "Ask one friend to test it and collect feedback",
            "Bring one improvement idea to Session 4",
        ]),
    ]


def session_4():
    return [
        dict(type="section", kicker="Session 4", title="Your own idea",
             subtitle="Architecture, improvements, and next steps"),

        dict(type="table", title="Architecture decision guide", col_widths=[1.5, 2], size=17,
             headers=["If you need…", "Start with"], rows=[
                ["An information or portfolio website", "HTML/CSS/JS + GitHub Pages"],
                ["A personal tracker", "Website + browser storage"],
                ["A shared tracker for a small team", "Google Form + Google Sheets"],
                ["Users, login, and saved data", "Frontend + Supabase"],
                ["Payments, emails, or custom rules", "Frontend + backend (e.g. Render) + database"],
                ["A mobile app", "Mobile-friendly website first; native app later"],
             ]),

        dict(type="steps", title="Example: a growing app", steps=[
            ("Static site", "GitHub Pages"),
            ("+ Data", "Supabase database"),
            ("+ Login", "Supabase Auth"),
            ("+ Server logic", "Python backend on Render"),
            ("+ Mobile", "Installable web app, then native"),
        ], caption="Add complexity only when the problem needs it"),

        dict(type="table", title="Hands-on: Plan your project", col_widths=[1, 2], headers=["Item", "Your plan"],
             rows=[
                ["Version 1 features (max 3)", ""],
                ["Architecture choice", ""],
                ["Where data lives", ""],
                ["Who will test it first", ""],
                ["Version 2 ideas", ""],
             ], notes="Give 10–15 minutes, then review a few plans live with the group."),

        dict(type="bullets", title="Project reviews", items=[
            "Volunteers share their screen and project",
            "What works well?",
            "What is the **smallest next improvement**?",
            "Is the architecture right for the problem?",
        ]),

        dict(type="bullets", title="Keep going after this program", items=[
            "Build **one small project every week**",
            "Reuse your **prompt template** and requirements worksheet",
            "Commit often; publish and share your work",
            "Learn gradually: JavaScript basics, databases, then backends",
            "Stay in the community group for questions and ideas",
        ]),
    ]


def slides():
    return [
        dict(type="title", kicker=c.BRAND, title=c.PROGRAM_NAME,
             subtitle="Turn your idea into a working digital tool",
             meta=[f"{c.PROGRAM_DATES}  ·  {c.PROGRAM_TIME}", f"Mentor: {c.PRESENTER_NAME}"]),

        dict(type="table", title="Program roadmap", col_widths=[0.7, 1.6, 1.8],
             headers=["Session", "Topic", "Outcome"], rows=[
                ["1", "Setup and planning", "Working tools and a project plan"],
                ["2", "Build with AI", "First working version"],
                ["3", "Test and publish", "A tested, published project"],
                ["4", "Your own idea", "Architecture and roadmap for your project"],
             ]),

        dict(type="bullets", title="How we will work", items=[
            "**Laptop required**—follow along live",
            "Ask questions in chat anytime",
            "Stuck? Share the **exact error message**",
            "Small steps: **working > perfect**",
            "Be respectful; don't share others' personal information",
        ]),

        *session_1(),
        *session_2(),
        *session_3(),
        *session_4(),

        dict(type="title", kicker="Congratulations", title="You built it! 🎉",
             subtitle="From idea to a working, published tool",
             meta=[f"Feedback: {c.FEEDBACK_LINK}", f"Contact: {c.CONTACT}"]),
    ]
