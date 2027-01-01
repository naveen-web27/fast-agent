# Live Demo Script — Expense Tracker with AI (18 minutes)

## Before the webinar

- [ ] Create an empty folder, such as `Documents/webinar-demo`, and open it in VS Code.
- [ ] Sign in to the AI agent and confirm it works.
- [ ] Increase the VS Code font size for screen sharing.
- [ ] Turn off notifications.
- [ ] Keep the finished backup open in another tab: [demo/expense-tracker/index.html](demo/expense-tracker/index.html).
- [ ] Rehearse these prompts at least twice. AI output can differ each time, so be ready to adapt.

## Step 1 — Show the requirements (2 minutes)

> **Problem:** A small shop owner doesn't know how much they spend each month.
> **Users:** One shop owner on a laptop or phone.
> **Inputs:** Date, description, category, amount.
> **Outputs:** Expense list, total, and category summary.

## Step 2 — Ask for a plan first (3 minutes)

```text
I want to build a simple expense tracker for a small shop owner.

Inputs: date, description, category (Rent, Stock, Salary, Utilities, Other), amount in rupees.
Outputs: a list of expenses, the total amount, and the total for each category.

Constraints:
- A single index.html file with HTML, CSS, and JavaScript
- No frameworks or server
- Mobile-friendly and simple

Before writing code, give me a short plan with 3 to 5 steps.
```

*Point out:* Asking for a plan first makes it easier to check the approach before spending more tokens.

## Step 3 — Build the first feature (5 minutes)

```text
Follow the plan. Build only the first version:
- A form to add an expense
- A list showing added expenses
- The total amount

Validate that the description is not empty and the amount is greater than zero.
```

Open `index.html` in the browser. Add two expenses and verify the total manually.

## Step 4 — Add one improvement (4 minutes)

```text
Now add:
1. A delete button for each expense
2. Save expenses in the browser with localStorage so they remain after refreshing
3. A summary showing the total for each category

Don't change the existing design unnecessarily.
```

Refresh the page to show that the data remains.

## Step 5 — Test and fix (3 minutes)

Demonstrate testing:

- Submit an empty form
- Enter a negative or zero amount
- Delete an expense and check the total updates

If something fails, show how to report it:

```text
When I enter 0 as the amount, the expense is still added.
Expected: show an error and don't add it.
Fix only this issue.
```

*Point out:* A specific bug report uses fewer tokens and gets a better fix than "it's not working."

## Step 6 — Explain next steps (1 minute)

- **Publish:** Push to GitHub and enable GitHub Pages.
- **Share data across devices or users:** Use Google Sheets or Supabase.
- **Add login and business rules:** Add a backend and a database.

Save the detailed GitHub and deployment steps for the paid program.

## Prompt template for attendees

```text
I want to build: [solution]
Users: [who will use it]
Problem: [what it solves]
Inputs: [what users enter]
Outputs: [what users see]
Must-have features:
1.
2.
3.
Constraints: [technology, device, budget]

First ask me about anything unclear.
Then give me a short plan.
Build one feature at a time and tell me how to test it.
```
