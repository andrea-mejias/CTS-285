# M4 Lab Evidence Record

## Answer Flow Lab

**Initial design decision tested:** Two-attempt rule location

**Scenario that exposed the issue:** Wrong twice, then reveal

### Consequence Observed
The system must distinguish between three outcomes; first correct try, second correct try, and two missed tries. Those three outcomes must also survive interruption and reloading. Without business logic, evidence can be lost easily within this decision.

### Revision Made
I changed the two-attempt rule decision and made it so that it reuses business logic instead of using a screen or button handler. This will record evidence for each attempt session until finished and will be usable for feedback and storage properties.

### What Changed After Revision
Before the revision, any interruptions or reloads would erase each attempt's data. After the revision, all data from each attempt is stored for results and can reconstruct from where the user has left off. Curators can successfully distinguish each outcome with this revision.

---

## Memory Bank & Curator Retrieval Lab
**Initial design decision tested:** Ten-problem limit enforcement

**Scenario that exposed the issue:** Attempt to add an 11th problem

### Consequence Observed
The cconstraint that is visible is that the 10-problem-ceiling requirement has to be in the model and not the UI itself, as the stress test of adding an 11th problem exposes the open gap. A rule or addition must reject that attempt, otherwise a reload or any other bypasses could make that consequence happen.

### Revision Made
I revised the learner performance requirement to display all results for the user to keep in mind, along with preserving the problem identity. Originally, it was only showing the answer for a problem which would not give much information and would not preserve an identity from the problem.

### What Changed After Revision
After revising, learner performance showed improvement as it displayed all results for the user to comprehend, while the problem identified was preserved for use of storing in session data and the memory bank.

---

## Cross-Lab Finding
When reading the requirements, you cannot get much as you do not find the reveal of how an attempt will be erased by interruption or reload. The systems made visible that where the current state resides and how evidence is written are design decisions with consequences that are invisible until said user strains the boundary with either a reload, a session close, or adding an 11th problem in the memory bank.

## Revised / New Design Question
The one question I have that should guide my design investigation should be this: "At what moment does each attempt get written with detailed evidence in order to succeed the retrieval query?"
