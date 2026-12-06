"""Starting content for a brand-new Aetherstar database.

This file is only a *starting point*. After the site is running, admins
add, edit, and import opportunities from the Manage page, so you should
never need to edit this file again.

IMPORTANT ABOUT DEADLINES
    Most programs publish new dates every year. Dates below that are marked
    ESTIMATED = True are best guesses based on typical timing for the
    2026-27 cycle, and the site labels them "(est.)". Check each program's
    website, then fix the date on the Manage page.
"""

SUBJECTS = [
    ("mathematics", "Mathematics"),
    ("physics", "Physics"),
    ("chemistry", "Chemistry"),
    ("biology", "Biology"),
    ("computer-science", "Computer Science"),
    ("economics", "Economics"),
    ("writing-language", "Writing & Language"),
    ("interdisciplinary", "Interdisciplinary"),
]

TYPES = [
    ("competition", "Competition"),
    ("summer-program", "Summer Program"),
    ("scholarship", "Scholarship"),
    ("volunteering", "Volunteering"),
    ("job-internship", "Job / Internship"),
    ("research", "Research"),
    ("online-course", "Online Course"),
    ("misc", "Misc"),
]

# Who an opportunity is for. Listed youngest first; the order is the order
# of the buttons on the Discover page.
LEVELS = [
    ("middle-school", "Middle School"),
    ("high-school", "High School"),
    ("college", "College"),
]

# Starting-point essay prompts. They are NOT copied from any official
# application: students should compare them with the real form and edit.
PROMPT_FIT = ("Why are you interested in this program, and what do you hope "
              "to learn? | 250")
PROMPT_PROJECT = ("Describe a project or problem you worked on that you are "
                  "proud of. | 300")
PROMPT_CHALLENGE = ("Describe a challenge you faced and what you did about "
                    "it. | 250")


def opp(name, organization, description, url, type, subjects, grades=(9, 12),
        difficulty=2, mode="online", where=None, cost="Free", free=True,
        deadline="", note="", estimated=True, prompts=()):
    """Build one opportunity in the same shape as the admin form.

    ``where`` is (city, state, latitude, longitude) for in-person programs.
    """
    city, state, latitude, longitude = where or ("", "", "", "")
    return {
        "name": name, "organization": organization,
        "description": description, "url": url, "type": type,
        "subjects": subjects, "min_grade": grades[0], "max_grade": grades[1],
        "difficulty": difficulty, "mode": mode, "city": city,
        "state": state, "latitude": latitude, "longitude": longitude,
        "cost": cost, "is_free": "1" if free else "0",
        "deadline": deadline, "deadline_note": note,
        "deadline_estimated": "1" if estimated else "0",
        "prompts": "\n".join(prompts),
    }


OPPORTUNITIES = [
    # ----------------------------------------------------------- Competitions
    opp("USA Computing Olympiad (USACO)", "USACO",
        "Online programming contests with four divisions, from Bronze to "
        "Platinum. Solve algorithm problems and move up a division.",
        "https://usaco.org", "competition", ["computer-science"],
        difficulty=2, deadline="2026-12-21",
        note="Monthly contests Dec-Mar; check the site for exact windows"),
    opp("AMC 10 / AMC 12", "Mathematical Association of America",
        "The first step toward the USA Math Olympiad. Schools register and "
        "students take a 75-minute multiple-choice exam.",
        "https://www.maa.org/math-competitions", "competition",
        ["mathematics"], difficulty=2,
        note="Registration opens in late summer; exams in November"),
    opp("HMMT February", "Harvard-MIT Mathematics Tournament",
        "One of the largest high school math tournaments, held in "
        "Cambridge with individual and team rounds.",
        "https://www.hmmt.org", "competition", ["mathematics"],
        difficulty=3, mode="in-person",
        where=("Cambridge", "MA", 42.37, -71.11),
        cost="Fee per team", free=False, deadline="2027-01-15"),
    opp("F=ma Exam and USA Physics Olympiad", "American Association of "
        "Physics Teachers",
        "A 75-minute mechanics exam that qualifies top scorers for the "
        "USA Physics Olympiad. Registered through a teacher.",
        "https://www.aapt.org/physicsteam", "competition", ["physics"],
        difficulty=3, deadline="2027-01-20"),
    opp("Physics Bowl", "American Association of Physics Teachers",
        "A fun, team-friendly physics contest held at your school. Good "
        "first contest before the Olympiad track.",
        "https://www.aapt.org/physicsteam", "competition", ["physics"],
        difficulty=1, deadline="2027-03-15", cost="Small fee", free=False),
    opp("U.S. National Chemistry Olympiad (USNCO)", "American Chemical "
        "Society",
        "Local section exams in spring lead to a national exam and a "
        "chance at the team that represents the U.S. abroad.",
        "https://www.acs.org/education/students/highschool/olympiad.html",
        "competition", ["chemistry"], difficulty=3, deadline="2027-02-15",
        note="Registered through your local ACS section"),
    opp("USA Biology Olympiad (USABO) Open Exam", "Center for Excellence "
        "in Education",
        "An online exam that starts the path to the national biology "
        "team. Covers cell biology, genetics, ecology and more.",
        "https://www.usabo-trc.org", "competition", ["biology"],
        difficulty=3, deadline="2027-01-31"),
    opp("Moody's Mega Math Challenge", "SIAM",
        "Teams of up to five students get 14 hours to model a real-world "
        "problem and write up their solution.",
        "https://m3challenge.siam.org", "competition",
        ["mathematics", "interdisciplinary"], grades=(9, 12), difficulty=2,
        deadline="2027-02-15"),
    opp("National Economics Challenge", "Council for Economic Education",
        "Team quiz-bowl style competition on micro and macroeconomics, "
        "with state rounds leading to a national final.",
        "https://www.councilforeconed.org", "competition", ["economics"],
        difficulty=2, deadline="2027-01-15"),
    opp("Blue Ocean Student Entrepreneur Competition", "Blue Ocean "
        "Competition",
        "Pitch an original business idea to judges. Listed on the "
        "original Aetherstar site.",
        "https://blueoceancompetition.org", "competition",
        ["economics", "interdisciplinary"], difficulty=2,
        deadline="2027-02-22"),
    opp("Wharton Global High School Investment Competition", "University "
        "of Pennsylvania, Wharton",
        "Teams build and defend a portfolio strategy. Listed on the "
        "original Aetherstar site.",
        "https://globalyouth.wharton.upenn.edu/competitions/"
        "investment-competition/", "competition", ["economics"],
        difficulty=2, mode="hybrid",
        where=("Philadelphia", "PA", 39.95, -75.19), deadline="2027-09-12",
        note="Registration usually opens in the summer"),
    opp("John Locke Global Essay Competition", "John Locke Institute",
        "Write an essay of up to 2,000 words on a set question in "
        "philosophy, politics, economics, history, psychology or theology. "
        "Listed on the original Aetherstar site.",
        "https://www.johnlockeinstitute.com/essay-competition",
        "competition", ["writing-language", "economics"], difficulty=3,
        deadline="2027-04-01"),
    opp("Scholastic Art & Writing Awards", "Alliance for Young Artists & "
        "Writers",
        "The country's longest-running recognition program for teen "
        "writers and artists. Regional deadlines come first.",
        "https://www.artandwriting.org", "competition",
        ["writing-language"], difficulty=2, deadline="2027-01-10",
        note="Regional deadlines vary between December and January"),
    opp("New York Times Student Contests", "The New York Times Learning "
        "Network",
        "Year-round contests for writing, editorials, podcasts and more, "
        "with free entry.",
        "https://www.nytimes.com/section/learning", "competition",
        ["writing-language"], difficulty=1,
        note="Rolling: new contests are announced throughout the year"),
    opp("Poetry Out Loud", "National Endowment for the Arts",
        "Recite classic and contemporary poems. Starts with a contest at "
        "your school and can lead to state and national finals.",
        "https://www.poetryoutloud.org", "competition",
        ["writing-language"], difficulty=1,
        note="School contests run December through February"),
    opp("Congressional App Challenge", "U.S. House of Representatives",
        "Build an app and submit it to your congressional district's "
        "contest.",
        "https://www.congressionalappchallenge.us", "competition",
        ["computer-science"], difficulty=2,
        note="Opens in spring; entries due in the fall"),
    opp("picoCTF", "Carnegie Mellon University",
        "A beginner-friendly online cybersecurity contest. Learn by "
        "solving puzzles about cryptography, web security and more.",
        "https://picoctf.org", "competition", ["computer-science"],
        difficulty=1, note="Annual event each March"),
    opp("Regeneron ISEF (affiliated science fairs)", "Society for Science",
        "Students present original research at a local or state science "
        "fair; top projects advance to the international fair.",
        "https://www.societyforscience.org/isef", "competition",
        ["interdisciplinary", "biology", "physics", "chemistry"],
        difficulty=3, mode="in-person",
        note="Fairs run January to March; check your region"),
    opp("New Jersey TSA High School State Conference", "NJ TSA",
        "Compete in over 30 technology and engineering events; winners "
        "advance to the national conference. Listed on the original "
        "Aetherstar site.",
        "https://njtsa.tcnj.edu", "competition", ["interdisciplinary"],
        difficulty=2, mode="in-person",
        where=("Ewing", "NJ", 40.27, -74.78), cost="Membership fee",
        free=False, note="Held each spring at TCNJ"),

    # -------------------------------------------------------- Summer programs
    opp("PROMYS", "Boston University",
        "Six weeks of deep number theory with problem sets, seminars and "
        "a community of young mathematicians.",
        "https://promys.org", "summer-program", ["mathematics"],
        grades=(10, 11), difficulty=3, mode="in-person",
        where=("Boston", "MA", 42.35, -71.10), cost="Financial aid offered",
        free=False, deadline="2027-02-15",
        prompts=[PROMPT_FIT, PROMPT_PROJECT]),
    opp("Canada/USA Mathcamp", "Mathcamp",
        "Five weeks of math beyond the school curriculum, with a "
        "qualifying quiz as part of the application.",
        "https://www.mathcamp.org", "summer-program", ["mathematics"],
        grades=(9, 11), difficulty=3, mode="in-person",
        cost="Financial aid offered", free=False, deadline="2027-03-15",
        note="Location changes year to year"),
    opp("Research Science Institute (RSI)", "Center for Excellence in "
        "Education at MIT",
        "A free six-week program where students do original research "
        "with scientists and finish with a paper and talk.",
        "https://www.cee.org/research-science-institute",
        "summer-program", ["interdisciplinary", "mathematics", "biology"],
        grades=(11, 11), difficulty=3, mode="in-person",
        where=("Cambridge", "MA", 42.37, -71.11), deadline="2026-12-01",
        prompts=[PROMPT_FIT, PROMPT_PROJECT, PROMPT_CHALLENGE]),
    opp("Telluride Association Summer Program", "Telluride Association",
        "Free six-week seminars in the humanities and social sciences, "
        "taught by university faculty.",
        "https://www.tellurideassociation.org", "summer-program",
        ["writing-language", "interdisciplinary"], grades=(10, 11),
        difficulty=3, mode="in-person", deadline="2027-02-01",
        note="Campus location varies",
        prompts=[PROMPT_FIT, PROMPT_CHALLENGE]),
    opp("Girls Who Code Summer Programs", "Girls Who Code",
        "Free coding programs for girls and nonbinary students, with "
        "project-based learning and a supportive cohort.",
        "https://girlswhocode.com", "summer-program",
        ["computer-science"], difficulty=1, deadline="2027-03-15"),

    # ----------------------------------------------------------------- Research
    opp("MIT PRIMES-USA", "MIT Department of Mathematics",
        "A year-long research program for high school students outside "
        "the Boston area, with a mentor and a final paper.",
        "https://math.mit.edu/research/highschool/primes", "research",
        ["mathematics"], grades=(10, 11), difficulty=3,
        deadline="2026-12-01"),
    opp("Simons Summer Research Program", "Stony Brook University",
        "Five weeks working in a university lab with a faculty mentor.",
        "https://www.stonybrook.edu/simons", "research",
        ["interdisciplinary", "biology", "chemistry", "physics"],
        grades=(11, 11), difficulty=3, mode="in-person",
        where=("Stony Brook", "NY", 40.91, -73.12), deadline="2027-02-01",
        prompts=[PROMPT_FIT, PROMPT_PROJECT]),
    opp("Stanford Institutes of Medicine Summer Research (SIMR)",
        "Stanford University",
        "Biomedical research alongside Stanford scientists and "
        "physicians, plus lectures on medicine.",
        "https://simr.stanford.edu", "research", ["biology"],
        grades=(11, 11), difficulty=3, mode="in-person",
        where=("Stanford", "CA", 37.43, -122.17), deadline="2027-03-01",
        prompts=[PROMPT_FIT, PROMPT_CHALLENGE]),
    opp("Jackson Laboratory Summer Student Program", "The Jackson "
        "Laboratory",
        "Ten weeks of genetics and genomics research in Bar Harbor with "
        "a lab mentor.",
        "https://www.jax.org/education-and-learning", "research",
        ["biology"], grades=(11, 12), difficulty=3, mode="in-person",
        where=("Bar Harbor", "ME", 44.39, -68.20), cost="Stipend offered",
        deadline="2027-02-01"),
    opp("ACS Project SEED", "American Chemical Society",
        "Paid summer research in a chemistry lab for students from "
        "families with limited income.",
        "https://www.acs.org", "research", ["chemistry"], grades=(11, 12),
        difficulty=2, mode="in-person", cost="Paid",
        note="Deadlines vary by local ACS section"),

    # ------------------------------------------------------ Jobs / internships
    opp("NIH Summer Internship Program", "National Institutes of Health",
        "Paid summer internship in an NIH lab for students at least 16 "
        "years old.",
        "https://www.training.nih.gov/programs/sip", "job-internship",
        ["biology", "interdisciplinary"], grades=(10, 12), difficulty=3,
        mode="in-person", where=("Bethesda", "MD", 39.00, -77.10),
        cost="Paid", free=True, deadline="2027-03-01",
        prompts=[PROMPT_FIT, PROMPT_PROJECT]),
    opp("Bank of America Student Leaders", "Bank of America",
        "Paid summer internship at a local nonprofit, plus a leadership "
        "summit in Washington, D.C.",
        "https://about.bankofamerica.com/en/making-an-impact/"
        "student-leaders", "job-internship", ["interdisciplinary"],
        grades=(11, 12), difficulty=2, mode="in-person", cost="Paid",
        deadline="2027-01-31", note="Placement depends on local markets",
        prompts=[PROMPT_FIT, PROMPT_CHALLENGE]),

    # ---------------------------------------------------------- Online courses
    opp("Art of Problem Solving classes", "Art of Problem Solving",
        "Live online math and computer science classes, from pre-algebra "
        "through contest-level problem solving.",
        "https://artofproblemsolving.com/school", "online-course",
        ["mathematics", "computer-science"], difficulty=2,
        cost="Paid classes", free=False,
        note="Rolling: new sessions start several times a year"),
    opp("CS50x: Introduction to Computer Science", "Harvard University",
        "A free, self-paced introduction to programming and computer "
        "science with problem sets and a final project.",
        "https://cs50.harvard.edu/x", "online-course",
        ["computer-science"], difficulty=2, note="Rolling: start any time"),
    opp("MIT OpenCourseWare", "Massachusetts Institute of Technology",
        "Free lecture notes, problem sets and videos from hundreds of MIT "
        "courses in every subject.",
        "https://ocw.mit.edu", "online-course", ["interdisciplinary"],
        difficulty=3, note="Rolling: start any time"),
    opp("Khan Academy", "Khan Academy",
        "Free lessons, practice and AP-level courses in math, science, "
        "economics and more.",
        "https://www.khanacademy.org", "online-course",
        ["mathematics", "physics", "chemistry", "biology", "economics"],
        difficulty=1, note="Rolling: start any time"),
]
