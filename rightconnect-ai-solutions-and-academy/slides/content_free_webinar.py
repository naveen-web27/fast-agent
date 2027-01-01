import config as c


def slides():
    return [
        dict(type="title", kicker=f"{c.BRAND} · Free live webinar",
             title=c.WEBINAR_TITLE, subtitle=c.WEBINAR_SUBTITLE,
             meta=[f"{c.WEBINAR_DATE}  ·  {c.WEBINAR_TIME}", f"Host: {c.PRESENTER_NAME}"],
             notes="Welcome people as they join. Ask them to type their city and role "
                   "(student, professional, business owner) in the chat."),

        dict(type="bullets", title="About me", subtitle=f"{c.PRESENTER_NAME} · {c.PRESENTER_ROLE}",
             items=c.PRESENTER_HIGHLIGHTS,
             notes="Keep this under two minutes. Show credibility through real work, not a long CV."),

        dict(type="cards", title="What you will learn today", columns=3, cards=[
            ("1. Idea → requirements", "Turn a problem into a clear plan"),
            ("2. AI coding agents", "What they do well—and what you must check"),
            ("3. Better prompts", "Get useful results while using fewer tokens"),
            ("4. Live demo", "Build an expense tracker with AI"),
            ("5. Architecture", "Website, Sheets, database, or app?"),
            ("6. Next steps", "How to keep learning and building"),
        ], notes="Set expectations: this is an introduction with a live demo, not a full course."),

        dict(type="cards", title="Everyone has ideas", subtitle="Which of these sounds like you?", cards=[
            ("“I track expenses in a notebook.”", "A simple tracker can calculate totals automatically."),
            ("“My shop needs a website.”", "A static website can be published for free on GitHub Pages."),
            ("“I manage attendance in Excel.”", "A form plus a shared sheet can save hours."),
            ("“I have an app idea, but I can't code.”", "AI agents can help you build the first version."),
        ], notes="Ask: 'What problem would you like to solve?' Read a few chat answers aloud."),

        dict(type="bullets", title="What has changed with AI", items=[
            "AI agents can **plan, write, explain, and fix** code",
            "You still decide **what** to build and **check** the result",
            "The new skill: **clear thinking + clear instructions + testing**",
            "AI is a powerful assistant—not magic",
        ], notes="Be honest about limits. AI can make mistakes; the person guiding it is responsible for checking."),

        dict(type="steps", title="The Idea-to-App roadmap", steps=[
            ("Problem", "What hurts? Who has it?"),
            ("Requirements", "Inputs, outputs, must-haves"),
            ("Prompt", "Clear instructions to AI"),
            ("Build", "One feature at a time"),
            ("Test", "Check results and edge cases"),
            ("Publish", "Share it online"),
            ("Improve", "Use feedback"),
        ], caption="Small steps → fewer mistakes → fewer tokens",
           notes="This is the core framework of the whole webinar. Come back to it during the demo."),

        dict(type="table", title="Step 1: Define the problem", subtitle="Example: small shop expense tracker",
             headers=["Question", "Example answer"], col_widths=[1, 2], rows=[
                ["Who will use it?", "A small shop owner"],
                ["What problem?", "Doesn't know how much is spent each month"],
                ["Inputs", "Date, description, category, amount"],
                ["Outputs", "Expense list, total, and total by category"],
                ["Must-have features", "Add, delete, and save expenses"],
             ], notes="Fill this in before opening any AI tool. This is what makes the prompt good."),

        dict(type="compare", title="Step 2: Write a good prompt",
             left_title="Poor prompt", left_items=[
                 "“Make an expense app.”",
                 "No users, inputs, or outputs",
                 "AI guesses → many corrections",
                 "More tokens, more frustration",
             ],
             right_title="Clear prompt", right_items=[
                 "Who, problem, inputs, outputs",
                 "Must-have features listed",
                 "Constraints: one HTML file, mobile-friendly",
                 "Ask for a **plan first**, then build step by step",
             ], notes="Read the poor prompt aloud, then the clear one. Ask which one they would rather receive."),

        dict(type="code", title="Prompt template you can reuse", size=17, code="""
I want to build: [solution]
Users: [who will use it]
Problem: [what it solves]
Inputs: [what users enter]
Outputs: [what users see]
Must-have features: 1. ...  2. ...  3. ...
Constraints: [technology, device, budget]

First ask me about anything unclear.
Then give me a short plan.
Build one feature at a time and tell me how to test it.
""", caption="Attendees get this template after the webinar.",
             notes="Tell attendees to screenshot this slide. It is also shared in the follow-up message."),

        dict(type="cards", title="Tools we use", cards=[
            ("VS Code", "Free code editor where you and the AI work together"),
            ("AI coding agent", "Plans, writes, and explains code inside VS Code"),
            ("Git & GitHub", "Save versions of your work and publish it online"),
            ("Browser", "Open and test what you build"),
        ], notes="Only introduce them here. Installation and setup are covered in the paid program."),

        dict(type="section", kicker="Live demo", color="green",
             title="Let's build an expense tracker with AI",
             subtitle="Plan → build → test → improve",
             notes="Switch to VS Code. Follow demo-script.md. If the AI or internet fails, open the backup demo "
                   "in 01-free-webinar/demo/expense-tracker/index.html."),

        dict(type="bullets", title="Step 3: Test what AI builds", items=[
            "Does it **calculate correctly**? Check with a calculator",
            "What happens with **empty or wrong input**?",
            "Does data **stay after refreshing**?",
            "Does it work on a **mobile screen**?",
            "Don't understand the code? **Ask AI to explain it**",
        ], notes="Refer back to what you tested during the demo."),

        dict(type="bullets", title="Use fewer tokens, get better results", items=[
            "Give **clear requirements once** instead of changing direction repeatedly",
            "Build **one feature at a time**",
            "Share only **relevant files and error messages**",
            "**Test before** asking for the next change",
            "Report bugs precisely: what you did, expected vs actual",
            "**Never paste** passwords, API keys, or private customer data",
        ], notes="Tokens, quotas, and pricing differ by AI tool and plan. Advise attendees to check their tool's limits."),

        dict(type="table", title="Choose the right architecture", col_widths=[1.2, 1.4, 1.6], size=16,
             headers=["Need", "Start with", "Keep in mind"], rows=[
                ["Information website", "HTML + GitHub Pages", "Static content; no secrets in frontend code"],
                ["Personal tracker", "Website + browser storage", "Data stays on one device and browser"],
                ["Shared simple data", "Google Sheets", "Manage sharing permissions carefully"],
                ["Login + multi-user data", "Frontend + Supabase", "Needs proper access rules"],
                ["Custom server logic", "Backend on Render + database", "Deployment, security, and cost"],
                ["Mobile app", "Mobile-friendly website first", "Native apps and app stores come later"],
             ], notes="Start with the simplest option that solves the problem. Upgrade only when needed."),

        dict(type="cards", title="What you can build next", cards=[
            ("Business website", "Portfolio, shop, or service page"),
            ("Trackers", "Attendance, sales, inventory, or expenses"),
            ("Forms & bookings", "Enquiry, appointment, or registration forms"),
            ("Your own idea", "A first version you can show and improve"),
        ], notes="Connect back to the ideas people shared in the chat earlier."),

        dict(type="bullets", title=f"{c.BRAND}: {c.PROGRAM_NAME}",
             subtitle=f"{c.PROGRAM_DATES} · {c.PROGRAM_TIME}", size=22, items=[
                 "**Live, hands-on sessions** — build together step by step",
                 "**Setup:** VS Code, Git, Python, and an AI agent",
                 "**Build, test, and publish** a real project",
                 "**Plan your own idea** with the right architecture",
                 "Prompt templates and project checklists",
                 f"**{c.PROGRAM_PRICE}** · {c.PROGRAM_EARLY_BIRD_DEADLINE}",
                 f"Enroll: {c.ENROLL_LINK}",
             ], notes="Explain the offer clearly and without pressure: what is included, what is not, dates, price, "
                      "refund policy, and whether any AI tool costs are separate."),

        dict(type="title", kicker="Thank you", title="Questions?",
             subtitle="Bring your idea—let's discuss it",
             meta=[f"Feedback: {c.FEEDBACK_LINK}", f"Enroll: {c.ENROLL_LINK}", f"Contact: {c.CONTACT}"],
             notes="Answer questions. Share the feedback form link in the chat before closing."),
    ]
