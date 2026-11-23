# M4 Design Investigation Record

## Product Slice
US-01 - Gain Feedback

## Initial Question
What state has to survive between the first and second attempt, and where should that responsibility be stored?

## Planned Evidence
ERD / relationship model + Acceptance-criteria trace

## Evidence Actually Used
- Use-case boundary / actor-goal framing
- Behavior/state flow and two-attempt simulation
- Data-model/schema and Memory Bank constraint stress tests
- Interface/wireframe comparison and state audit
- Design complication and critique

## Findings
### Use-Case Boundary / Question Framing
The learner's goal is to either get an attempt in whether it's correct or not. The question is: What state will survive after the first or second attempt? What must survive in order to move forward with the two attempts and get the results?

### Behavior / State
This sharpened the question of how the attempt number survives if the flow remains held with tries being distinguishable and reveal being shown behind the second miss.

### Data / Persistence
The model made the consequence of exceeding the storage limit visible, as a sketch would not really present the need to fix that limit. Only a test run would expose the gap if the consequence was ever thought of.

### Memory Bank Constraint
This failed addition taught me that more than just logic is needed to make sure the limit does not exceed from other open gaps that expose the consequences alone.

**Constraint boundary selected:** both

### Interaction
If we were to only store a session summary, it would risk losing information. This changed and clarified my design thinking as having more structure would give a less risky consequence.

## Layer Boundary Notes
**Business behavior that should remain outside the interface:**
The visual feedback for each attempt should live outside the text interface so it can be reused by Flask.

**Data that can be stubbed now:**
The data of storage limits can be stubbed in memory as of right now so that preservation will be used for later.

## New Complication
**Response:** Block and gather more evidence

There is no evidence about cross-session resuming, hence why more evidence must be gathered.

## Build-Readiness Decision
**Disposition:** Revise

**Design decision:**
Current decision is to revise any flaws that were exposed by evidence from learns.

## Revision From Initial Thinking
Splitting or deferring would only leave the decision as useless, but revision would be easier as there are still ways to fix the decision along with finding more gaps within the design.

## Tradeoff Accepted
I accept the trade-off of exposed gaps within a learner's experience and chose to revise the flaws from there.

## Unresolved Uncertainty
What is still uncertain is if the state is stored despite any interruptions, which further emphasized if the requirement still stands during cross-sessions.

## Next Question
Will the current progress state survive from interrupting or resetting the device?

## Three-Layer Prototype Bridge
The text interface should have input and output display along with displaying feedback. Business logic should contain the two-attempt rule, a reveal gate, and a 10-item constraint. The stubbed data layer should have problems, attempts, sets, and results behind accessible functions.

## Trace Back to Product Work
FR-01 makes this slice very important to investigate as feedback is critical to DataMan's functionality working for all users involved.
