"""Demo accounts, default settings and sample Software Engineering questions.

Demo passwords are for local testing only. Change or delete these accounts before real use.
"""

DEMO_USERS = [
    ("Administrator", "admin@quiz.local", "Admin@123", "admin"),
    ("Faculty Demo", "faculty@quiz.local", "Faculty@123", "faculty"),
    ("Student Demo", "student@quiz.local", "Student@123", "student"),
]

SETTINGS = {"time_limit_minutes": "10", "questions_per_quiz": "5", "marks_per_question": "1"}

# (topic name, description, [(question, difficulty, [options], index of correct option)])
TOPICS = [
    ("SDLC", "Software Development Life Cycle phases and process models", [
        ("Which SDLC phase focuses on collecting and understanding user requirements?", "Easy",
         ["Construction", "Communication", "Deployment", "Maintenance"], 1),
        ("Which process model completes each phase before moving to the next in a linear sequence?",
         "Easy", ["Spiral model", "Agile model", "Waterfall model", "Prototyping model"], 2),
        ("In which phase is the finished software delivered to users and made available for use?",
         "Easy", ["Planning", "Modeling", "Construction", "Deployment"], 3),
        ("Which phase produces the project schedule, resource estimate and risk analysis?",
         "Medium", ["Planning", "Testing", "Deployment", "Maintenance"], 0),
        ("In which phase are the design models translated into working code?", "Medium",
         ["Communication", "Modeling", "Construction", "Planning"], 2),
    ]),
    ("Requirements Engineering", "Eliciting, specifying and validating requirements", [
        ("Which kind of requirement describes what the system should do?", "Easy",
         ["Non-functional requirement", "Functional requirement", "Performance constraint",
          "Design constraint"], 1),
        ("'The system shall respond to a search within 2 seconds' is an example of a:", "Medium",
         ["Functional requirement", "Business rule", "Non-functional requirement",
          "User story"], 2),
        ("Which diagram shows actors and how they interact with the system?", "Easy",
         ["Use case diagram", "Class diagram", "Gantt chart", "ER diagram"], 0),
        ("Which activity checks requirements for correctness and completeness?", "Medium",
         ["Requirements elicitation", "Requirements negotiation", "Requirements coding",
          "Requirements validation"], 3),
        ("Which technique gathers requirements by asking stakeholders questions directly?",
         "Easy", ["Code review", "Interviews", "Load testing", "Refactoring"], 1),
    ]),
    ("Software Design", "Design principles, UML models and architecture", [
        ("Which principle says a module should have only one reason to change?", "Medium",
         ["Liskov substitution principle", "Dependency inversion principle",
          "Single responsibility principle", "Interface segregation principle"], 2),
        ("Good modular design aims for:", "Medium",
         ["High coupling and low cohesion", "Low coupling and high cohesion",
          "High coupling and high cohesion", "Low coupling and low cohesion"], 1),
        ("Which UML diagram shows classes, attributes and the relationships between them?",
         "Easy", ["Sequence diagram", "Activity diagram", "Class diagram", "State diagram"], 2),
        ("Which UML diagram shows messages exchanged between objects over time?", "Easy",
         ["Sequence diagram", "Class diagram", "Component diagram", "Package diagram"], 0),
        ("An architecture that separates user interface, business logic and data into tiers is:",
         "Medium", ["Monolithic spaghetti design", "Layered architecture",
                    "Batch sequential design", "Blackboard design"], 1),
    ]),
    ("Software Testing", "Testing levels, techniques and strategies", [
        ("Testing individual functions or modules in isolation is called:", "Easy",
         ["System testing", "Acceptance testing", "Unit testing", "Integration testing"], 2),
        ("Testing the complete integrated system against its requirements is called:", "Easy",
         ["System testing", "Unit testing", "Stress testing", "Static testing"], 0),
        ("Testing without knowledge of the internal code structure is called:", "Medium",
         ["White-box testing", "Glass-box testing", "Structural testing", "Black-box testing"], 3),
        ("Re-running tests after a change to confirm nothing else has broken is:", "Medium",
         ["Regression testing", "Smoke testing", "Alpha testing", "Load testing"], 0),
        ("Which testing is performed by users to confirm the software meets their needs?",
         "Easy", ["Unit testing", "Acceptance testing", "Static analysis", "Code review"], 1),
    ]),
    ("Software Maintenance", "Corrective, adaptive and perfective maintenance", [
        ("Fixing defects found after the software has been delivered is:", "Easy",
         ["Adaptive maintenance", "Perfective maintenance", "Corrective maintenance",
          "Preventive maintenance"], 2),
        ("Changing software to work with a new operating system is:", "Medium",
         ["Adaptive maintenance", "Corrective maintenance", "Perfective maintenance",
          "Emergency repair"], 0),
        ("Adding features or improving performance of working software is:", "Medium",
         ["Corrective maintenance", "Perfective maintenance", "Adaptive maintenance",
          "Reverse engineering"], 1),
        ("Restructuring code without changing its external behaviour is called:", "Medium",
         ["Refactoring", "Regression", "Reengineering the requirements", "Prototyping"], 0),
        ("Which tool is commonly used for version control?", "Easy",
         ["MySQL", "Selenium", "Postman", "Git"], 3),
    ]),
]
