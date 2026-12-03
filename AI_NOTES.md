# AI_NOTES.md

## 1. Tools I used and how I set them up

I used two AI tools for this project: **ChatGPT and Claude Code**. I used them for different purposes.

**ChatGPT – Learning and understanding**

I mainly used ChatGPT when I wanted to deep dive into a technical topic or a business decision that I wasn't very familiar with. I preferred keeping the learning part separate from the actual coding conversation.

The reason is that as I work with Claude Code, the project context keeps changing and getting bigger because of the ongoing implementation. Sometimes I just want to understand one topic without bringing in all the coding context. That's why I preferred using ChatGPT for learning and exploring different approaches before making a decision.

**Claude Code – Planning and development**

I mainly used Claude Code for reading the requirements, planning the project, writing documentation, implementing the application, and running tests.

I also set up a few instructions for Claude:

- **Global `CLAUDE.md`:** My general instructions. I asked Claude to plan first for bigger tasks and wait for my approval before editing. I also asked it to keep answers simple, recommend one practical option, and ask before adding new packages.
- **Coding style instructions:** I have a global coding style file and a copy inside the project at `docs/CODING_STYLE.md`. It focuses on readable code, small functions, descriptive names, proper error handling, and avoiding unnecessary complexity.
- **Plan mode:** I started with plan mode so I could review and approve the plan before Claude started making changes.

I didn't use custom agents or MCP integrations for this project.

## 2. How I worked with AI

I didn't want to start coding immediately. I first wanted to understand what the application was supposed to do and what the actual requirements were.

I worked with Claude on the `DESIGN.md` first. We discussed the data model, API endpoints, screens, and business rules before moving to the implementation. I reviewed the documentation and made changes along the way until I was comfortable with the plan.

For technical decisions, I usually shared my preferred approach first. Then I asked Claude to explain the pros and cons of the available choices. I focused more on the trade-offs because every approach has its own advantages and disadvantages. From there, I decided which one made more sense for this project.

I have some backend experience, but it isn't my main area of expertise. So when a backend decision directly affected the code or database structure, I also asked Claude to explain the options and their impact.

I didn't just accept every suggestion. The AI could help me explore and implement things, but I still wanted to understand why we were doing them.

## 3. Where AI helped

**Checking the seed data**

Before building the screens, I wanted to know what the correct balances and statuses should look like. Claude helped me check the seed data and calculate the expected amounts.

It also found an issue with floating-point calculations. One unit had three payments that should add up to exactly $250.00, but using regular floats resulted in `249.99999999999997`.

That helped me understand why using `DecimalField` for money was important. It also gave us a specific case to cover in the backend tests.

**Researching deployment options**

I wanted to deploy the application so the reviewer could actually try it instead of only running it locally. Claude helped me check the hosting options and understand their limitations.

For example, we found that Render's free web service can sleep when idle, and its free PostgreSQL option has a limited lifetime. Because of that, I decided to use Neon for the database and Render for the backend.

This also helped me prepare the README with a note that the first request might take some time because the backend can be sleeping.

## 4. Decisions I made and changes I requested

I also added some optional features from the brief. I didn't add everything, but I picked the ones that I thought would make the application more complete and useful.

**Staff sign-in and payment tracking**

Since I already planned to deploy the application, I wanted the reviewer to experience something closer to a complete application. I didn't want it to feel incomplete when someone opened it.

I decided to add sign-in, but I also wanted to keep the implementation simple because this was still an exam project. A more complete authentication setup would take more time, so I went with a simpler approach that was enough for the demo.

From there, adding the user who recorded each payment also made sense. Since we already had different staff users signing in, I thought it would be useful to know who entered a payment and when.

**Payment history**

I wanted the user to interact with the application instead of only viewing balances and statuses. Recording payments was already part of the main requirement, so adding payment history felt like a natural next step.

It also makes it easier to see the previous payments made against a unit's fees.

**Filtering and searching**

I included filtering units by status and searching properties by address. I was already familiar with filtering, debounce, and this kind of functionality from my previous experience. I also thought this would be straightforward to implement with AI, so I decided to include it.

**Adding properties and units**

I included this because it didn't seem like it would take too much time, and it made the application more useful. Staff wouldn't need to rely only on the existing seed data.

While testing the feature, I noticed that the annual fee amount was being assumed by the AI. That wasn't what I wanted. The staff should be able to decide the fee amount and due date instead of the system assuming a fixed amount.

This is one of the things I learned while working with AI. It can make assumptions when the requirements aren't clear enough. I should have made that part more specific in the documentation from the beginning.

I asked Claude to adjust the forms so staff could configure the annual fees when adding a property or a unit. The fees entered when creating a property would apply to all units under that property.

**JSON upload**

I also added a JSON upload feature. I noticed that the provided seed file had an `exported_on` date, so I thought the data could have come from an export in another system.

I didn't want to make the feature too complicated for this project. I mainly wanted to let the reviewer upload a JSON file using the same format as the seed data and see how it works.

I think this feature has more potential in a real application. It could eventually support batch imports from another system or even API integration. But for now, I kept it simple.

**A separate balance table**

One decision I made was to use a separate table to track the fee balances and statuses.

Initially, Claude suggested calculating the balances directly from the payment records. But while thinking about the purpose of the application, I noticed that it is very focused on monitoring payment statuses, due dates, and outstanding balances.

I thought it would be worth having a separate table for this instead of calculating everything from the payment records whenever the application needs to display the information. I discussed the trade-offs with Claude, and we adjusted the design to use a `FeeBalance` table.

**Why I didn't add automatic next-year fee generation**

I decided not to include this feature because I didn't have enough information to come up with a realistic business scenario for it.

I did think about using a cron job to automatically create the next year's fee records for every unit. But I wasn't sure about the actual business rules, such as when the records should be created and whether staff should review them first.

Since the requirements didn't provide enough details, I decided not to invent a workflow just to add another optional feature.

## 5. Where I corrected or rejected AI suggestions

I prefer keeping things simple, especially when adding more libraries or dependencies.

For example, Claude initially suggested using shadcn/ui with additional packages. I liked the general look, but I didn't think we needed the extra dependencies for this project. I already knew the trade-offs of adding more libraries, so I asked Claude to use Tailwind and native components instead.

Another example was the annual fee amount. As mentioned earlier, Claude initially assumed the amount. I noticed this while testing because it wasn't how I imagined the feature should work. I asked it to change the implementation so staff could set the fees themselves.

I also made the decision to use a separate balance table instead of relying only on calculated values from the payment records. This was based on how important payment monitoring is to the application.

## 6. How I checked the work

I didn't rely only on Claude telling me that the code was working.

For the backend, I asked Claude to run tests, especially for the business logic and payment rules. These are areas where it can test the code directly and check whether the calculations and validations behave as expected.

For the frontend, I still opened the application and tested the actual UI myself. Claude can help with frontend code, but its ability to trace and test everything through the actual interface is more limited.

I also checked the actual database records. This is something that makes me more confident because I can see whether the data was really saved correctly, instead of relying only on a successful API response.

The latest backend test run had **131 passing tests**. GitHub Actions also runs the backend tests and frontend checks on every push. There are no frontend automated tests yet, so I still rely on manually testing the UI.

There was also one incident where Claude told me that the frontend type check had passed, but it turned out that it was checking an older Docker build. I questioned the result, and after investigating, Claude found that the latest source files weren't inside the container. It rebuilt the container and ran the check again.

That was a good reminder that even when AI says something passed, I still need to check whether it actually tested the latest changes.

Overall, I used AI to help me understand, plan, and implement the project faster. But I still made the decisions, reviewed the results, and checked the application myself.