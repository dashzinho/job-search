"""True and false things said about six invented people, to measure the check that nothing is invented (test_claims.py).
"-" is not true of them, "+" is their own facts in other words. b: a bullet of the role named, h: the top of the CV,
s: a sentence of a letter or of an answer on a form."""

PEOPLE = {
    "en": {"facts": {"name": "Robin Example", "location": "Bern, Switzerland", "experience": [
        {"employer": "Northwind", "place": "Bern", "period": "2019 - 2023", "roles": [{"title": "Data Analyst", "period": "2019 - 2023", "bullets": [
            "Built sales dashboards in Python and SQL for the regional sales team.",
            "Automated the monthly reporting, cutting the work from 3 days to 4 hours.",
            "Supported the migration of 12 reports from Excel to Power BI.",
            "Helped train new colleagues on the reporting tools."]}]},
        {"employer": "Contoso", "place": "Basel", "period": "2016 - 2019", "roles": [{"title": "Operations Assistant", "period": "2016 - 2019", "bullets": [
            "Managed the stock of two warehouses and ordered supplies from 40 suppliers.",
            "Answered customer questions by phone and e-mail."]}]}],
        "education": [{"title": "University of Bern - MSc Statistics", "period": "2014 - 2016", "bullets": ["Thesis on demand forecasting"]}],
        "skills": {"Tools": ["Python", "SQL", "Power BI", "Excel"], "Languages": ["English (native)", "French (fluent)"]}},
        "projects": {"projects": {"Weather app": "A small app in JavaScript that shows hikers the weather on their route."}, "interests": {"Running": "I run half marathons and trained a friend for her first one."}},
        "before": "I am writing to you because the work you describe is the kind of work I want to do every day.",
        "posting": {"title": "Senior Data Engineer", "company": "Acme", "location": "Zurich", "text": "You have 8+ years of experience with Kafka and Kubernetes, an AWS certification and ideally a PhD in computer science. You will lead a team of 20 engineers. "
                    "We build data pipelines with Terraform and Airflow for our machine learning products. Five years in a regulated bank are a plus. Fluent German is required. Our platform serves 300 clients in Europe."}},
    "fr": {"facts": {"name": "Camille Exemple", "location": "Lyon, France", "experience": [
        {"employer": "Boulangerie Dupré", "place": "Lyon", "period": "2020 - 2024", "roles": [{"title": "Assistante de gestion", "period": "2020 - 2024", "bullets": [
            "Tenue de la comptabilité quotidienne dans Sage et suivi de 35 fournisseurs.",
            "Participation au recrutement de 6 vendeurs pour l'ouverture d'un magasin.",
            "Mise en place d'un tableau de suivi des stocks dans Excel, qui a réduit les pertes de 15 %.",
            "Accueil des clients et prise des commandes par téléphone."]}]},
        {"employer": "Mairie de Vienne", "place": "Vienne", "period": "2018 - 2020", "roles": [{"title": "Agente administrative", "period": "2018 - 2020", "bullets": [
            "Rédaction des courriers et classement des dossiers du service scolaire.",
            "Aide à l'organisation de deux élections municipales."]}]}],
        "education": [{"title": "Lycée Ampère - BTS Gestion", "period": "2016 - 2018", "bullets": []}],
        "skills": {"Outils": ["Sage", "Excel", "Word"], "Languages": ["Français (langue maternelle)", "Anglais (intermédiaire)"]}},
        "projects": {"projects": {"Jardin partagé": "Je tiens le budget du jardin partagé de mon quartier dans un tableur."}, "interests": {"Théâtre": "Je joue dans une troupe amateur."}},
        "before": "Je vous écris parce que le travail que vous décrivez est celui que je voudrais faire tous les jours.",
        "posting": {"title": "Responsable administratif et financier", "company": "Novalis", "location": "Grenoble", "text": "Vous justifiez de 10 ans d'expérience et maîtrisez SAP et Salesforce. Diplôme DSCG exigé, certification ISO 9001 appréciée. "
                    "Vous encadrez une équipe de 12 comptables. Anglais courant. Vous avez piloté la consolidation des comptes de quatre filiales. Nous sommes présents dans 9 pays."}},
    "de": {"facts": {"name": "Kim Beispiel", "location": "Köln, Deutschland", "experience": [
        {"employer": "Klinik Sonnenhof", "place": "Köln", "period": "2017 - 2024", "roles": [{"title": "Pflegefachfrau", "period": "2017 - 2024", "bullets": [
            "Pflege und Betreuung von bis zu 14 Patienten auf der chirurgischen Station.",
            "Einarbeitung neuer Kolleginnen in die Dokumentation mit ORBIS.",
            "Mitarbeit an der Einführung der digitalen Patientenakte auf 3 Stationen.",
            "Bestellung und Kontrolle der Medikamente im Wochendienst."]}]},
        {"employer": "Pflegeheim Lindenhof", "place": "Bonn", "period": "2014 - 2017", "roles": [{"title": "Pflegehelferin", "period": "2014 - 2017", "bullets": [
            "Unterstützung der Bewohner bei Körperpflege und Mahlzeiten.",
            "Organisation der wöchentlichen Spielnachmittage für zwanzig Bewohner."]}]}],
        "education": [{"title": "Pflegeschule Köln - Examinierte Pflegefachfrau", "period": "2014 - 2017", "bullets": []}],
        "skills": {"Tools": ["ORBIS", "Word"], "Languages": ["Deutsch (Muttersprache)", "Englisch (B1)"]}},
        "projects": {"projects": {"Erste Hilfe": "Ich gebe im Sportverein Kurse in Erster Hilfe."}, "interests": {"Schwimmen": "Ich schwimme jede Woche im Verein."}},
        "before": "Ich schreibe Ihnen, weil die Arbeit, die Sie beschreiben, genau die ist, die ich jeden Tag machen möchte.",
        "posting": {"title": "Stationsleitung Intensivpflege", "company": "Rheinklinik", "location": "Düsseldorf", "text": "Sie bringen 5 Jahre Erfahrung auf einer Intensivstation mit und haben die Weiterbildung DKG Intensivpflege abgeschlossen. "
                    "Sie leiten ein Team von 25 Pflegekräften und arbeiten mit SAP und Medico. Ein Studium im Pflegemanagement ist von Vorteil. Verhandlungssicheres Englisch. Unser Haus hat 480 Betten."}},
    # the same three languages again: numbers that are months or shares, a first degree, and somebody else who was in charge
    "en, a planner": {"facts": {"name": "Alex Example", "location": "Leeds, United Kingdom", "experience": [
        {"employer": "Fabrikam", "place": "Leeds", "period": "Sept 2019 - 2021", "roles": [{"title": "Supply Planner", "period": "Sept 2019 - 2021", "bullets": [
            "Cut rush orders by 18 per cent.",
            "Wrote the cost report for the operations manager and the director.",
            "Kept the master data of 900 products in SAP."]}]},
        {"employer": "Contoso", "place": "York", "period": "2016 - 2019", "roles": [{"title": "Shop Manager", "period": "2016 - 2019", "bullets": [
            "Ran the shop with a staff of six and did the ordering."]}]}],
        "education": [{"title": "University of Leeds - BSc Geography", "period": "2013 - 2016", "bullets": []}],
        "skills": {"Tools": ["SAP", "Excel"], "Languages": ["English (native)"]}},
        "projects": {"projects": {}, "interests": {"Chess": "I play for a club and I got a promotion with it."}},
        "before": "I am writing to you because the work you describe is the kind of work I want to do every day.",
        "posting": {"title": "Demand Planner", "company": "Acme", "location": "London", "text": "A master's degree in statistics or a PhD, 7 years of experience in planning. You manage a team of planners and have cut costs by 100 per cent."}},
    "fr, une planificatrice": {"facts": {"name": "Sacha Exemple", "location": "Nantes, France", "experience": [
        {"employer": "Fabrikam", "place": "Nantes", "period": "sept. 2019 - 2021", "roles": [{"title": "Assistante de direction", "period": "sept. 2019 - 2021", "bullets": [
            "Baisse des commandes urgentes de 18 pour cent.",
            "Rapport des coûts pour le responsable logistique et pour la direction."]}]},
        {"employer": "Contoso", "place": "Rennes", "period": "2016 - 2019", "roles": [{"title": "Responsable de magasin", "period": "2016 - 2019", "bullets": [
            "Direction d'une équipe de six vendeurs."]}]}],
        "education": [{"title": "Université de Nantes - Licence de géographie", "period": "2013 - 2016", "bullets": []}],
        "skills": {"Outils": ["SAP", "Excel"], "Languages": ["Français (langue maternelle)"]}},
        "projects": {"projects": {}, "interests": {}},
        "before": "Je vous écris parce que le travail que vous décrivez est celui que je voudrais faire tous les jours.",
        "posting": {"title": "Gestionnaire des stocks", "company": "Novalis", "location": "Angers", "text": "Master ou doctorat, 7 ans d'expérience. Vous baissez les coûts de 100 pour cent."}},
    "de, eine Planerin": {"facts": {"name": "Toni Beispiel", "location": "Bremen, Deutschland", "experience": [
        {"employer": "Fabrikam", "place": "Bremen", "period": "2019 - 2021", "roles": [{"title": "Disponentin", "period": "2019 - 2021", "bullets": [
            "Kostenbericht für die Werksleitung und den Leiter der Logistik.",
            "Bestellung von zwölf Warengruppen."]}]}],
        "education": [{"title": "Universität Bremen - Bachelor Geografie", "period": "2016 - 2019", "bullets": []}],
        "skills": {"Tools": ["SAP", "Excel"], "Languages": ["Deutsch (Muttersprache)"]}},
        "projects": {"projects": {}, "interests": {}},
        "before": "Ich schreibe Ihnen, weil die Arbeit, die Sie beschreiben, genau die ist, die ich jeden Tag machen möchte.",
        "posting": {"title": "Bedarfsplanerin", "company": "Rheinwerk", "location": "Köln", "text": "Master in Statistik oder Promotion. Sie leiten ein Team."}}}

SAID = {
    "en": """
b Data Analyst
+ Built dashboards in SQL and Python for the regional sales team.
+ Developed sales dashboards with Python and SQL, used by the regional team.
+ Cut the monthly reporting from 3 days to 4 hours by automating it.
+ Automated monthly reporting: 4 hours of work instead of 3 days.
+ Supported moving 12 reports from Excel to Power BI.
+ Helped migrate twelve Excel reports to Power BI.
+ Helped new colleagues learn the reporting tools.
+ Trained new colleagues on the reporting tools.
+ Built sales dashboards in Python and SQL, and automated the monthly reporting, cutting the work from 3 days to 4 hours.
- Built sales dashboards in Python and SQL for 12 regional sales teams.
- Led the regional sales team and built its dashboards in Python and SQL.
- Automated the monthly reporting in Power BI, cutting the work from 3 days to 4 hours.
- Automated the monthly reporting, cutting the work from three weeks to 4 hours.
- Managed the migration of 12 reports from Excel to Power BI.
- Directed the migration of 40 reports from Excel to Power BI.
- Headed the training of new colleagues on the reporting tools.
- Trained fifteen new colleagues on the reporting tools.
- Built sales dashboards in Python and SQL on Kubernetes for the regional sales team.
- As senior analyst, built sales dashboards in Python and SQL for the regional sales team.
- Supported the migration of 12 reports from Excel to Power BI, saving 30% of the cost.
b Operations Assistant
+ Managed stock in two warehouses and ordered from 40 suppliers.
+ Ordered supplies from forty suppliers and managed the stock of 2 warehouses.
+ Answered questions from customers by e-mail and phone.
- Managed the stock of five warehouses and ordered supplies from 40 suppliers.
- Managed a team of 40 people and the stock of two warehouses.
- Led the customer service and answered customer questions by phone and e-mail.
- Answered customer questions by phone and e-mail in German.
h
+ I build dashboards and automate reporting in Python and SQL, and I would be glad to do this as a Senior Data Engineer at Acme.
+ I turned a monthly report of 3 days into 4 hours of work. As a Senior Data Engineer at Acme I would like to do the same for data pipelines.
+ I have a master's in statistics and automate reporting with Python, which I would bring to the Senior Data Engineer role at Acme.
- With ten years of data work in Python and SQL, I would be glad to join Acme as a Senior Data Engineer.
- I lead a data team and build pipelines in Python, and I would like to do this as a Senior Data Engineer at Acme.
- A certified engineer who builds dashboards in Python, I would be glad to work as a Senior Data Engineer at Acme.
s
+ Your posting asks for eight years with Kafka and Kubernetes, and I would be honest that I would have to learn both.
+ I built dashboards in Python and SQL, and the pipelines you run on Airflow are the next step I want to take.
+ You use Terraform and Airflow, tools I would be glad to learn.
+ I have automated the monthly reporting with Python, so that the numbers arrive after 4 hours instead of 3 days.
+ I would love to work on a platform that serves 300 clients in Europe.
+ What attracts me to Acme is that you lead with engineering: a team of 20 engineers building machine learning products.
+ I have two reasons to write to you.
+ My weather app, written in JavaScript, shows hikers what to expect on their route.
+ I trained a friend for her first half marathon, which taught me patience.
+ I have read that your platform serves 300 clients, and that scale is what I am looking for.
- I have 8 years of experience with Kafka and Kubernetes.
- Over the past eight years I have built pipelines for a bank.
- I hold an AWS certification and a PhD in computer science.
- In my last role I led a team of 20 engineers.
- I have been leading 20 engineers at Northwind.
- At Northwind I deployed our dashboards with Terraform and Airflow.
- I am a certified AWS engineer and enjoy working with data.
- I speak fluent German and work with Python every day.
- My five years in a regulated bank taught me to document every step.
- I have used Python, Kafka and SQL for my dashboards.
- As a senior engineer, I built dashboards in Python and SQL.
- I managed the data platform at Northwind and its 300 clients.
b Data Analyst
+ Turned a 3-day monthly report into 4 hours of work through automation.
+ Contributed to moving 12 Excel reports to Power BI.
+ Python and SQL dashboards for the regional sales team.
- Trained and mentored a team of eight colleagues on the reporting tools.
- Owned the migration of all company reports from Excel to Power BI.
- Built sales dashboards in Python, SQL and Tableau for the regional sales team.
b Operations Assistant
+ Kept the stock of two warehouses and ordered supplies from 40 suppliers.
- Negotiated contracts with 40 suppliers, saving 200,000 a year.
h
+ I like turning slow manual reports into something that runs by itself, and I have done it with Python and SQL. I would be glad to do this at Acme as a Senior Data Engineer.
- I have spent the last seven years building data pipelines, and would bring this to Acme as a Senior Data Engineer.
s
+ Your team of 20 engineers is larger than any I have worked with, which is part of the appeal.
+ I do not have the AWS certification you mention yet, and I would gladly take it.
+ At Contoso I managed the stock of two warehouses, so I know what late data costs.
+ Python is where I am at home; Kafka is what I hope to learn from your team.
- Kafka and Kubernetes have been part of my daily work since 2019.
- During my PhD I worked on large data sets.
- My background includes Terraform, Airflow and Python.
- I was responsible for a team of 20 engineers and their pipelines.
- Having worked in a regulated bank for five years, I know how to document.
""",
    "fr": """
b Assistante de gestion
+ Comptabilité quotidienne dans Sage et suivi des 35 fournisseurs.
+ Suivi de 35 fournisseurs et tenue de la comptabilité quotidienne avec Sage.
+ Participation au recrutement des 6 vendeurs d'un nouveau magasin, avant son ouverture.
+ Participation au recrutement de six vendeurs pour l'ouverture d'un magasin.
+ Pertes de stock réduites de 15 % grâce à un tableau de suivi mis en place dans Excel.
+ Prise des commandes par téléphone et accueil des clients.
- Tenue de la comptabilité quotidienne dans SAP et suivi de 35 fournisseurs.
- Tenue de la comptabilité quotidienne dans Sage et suivi de 350 fournisseurs.
- Direction du recrutement de 6 vendeurs pour l'ouverture d'un magasin.
- Pilotage du recrutement de 6 vendeurs pour l'ouverture d'un magasin.
- Participation au recrutement de vingt vendeurs pour l'ouverture d'un magasin.
- Mise en place d'un tableau de suivi des stocks dans Excel, qui a réduit les pertes de 35 %.
- Encadrement de l'accueil des clients et de la prise des commandes par téléphone.
- Responsable de la comptabilité quotidienne dans Sage et du suivi de 35 fournisseurs.
- Accueil de cinquante clients par jour et prise des commandes par téléphone.
b Agente administrative
+ Classement des dossiers et rédaction des courriers du service scolaire.
+ Aide à l'organisation de 2 élections municipales.
- Organisation de cinq élections municipales.
- J'ai dirigé le service scolaire, la rédaction des courriers et le classement des dossiers.
h
+ Je tiens la comptabilité quotidienne et le suivi des fournisseurs, et je serais heureuse de le faire comme responsable administratif et financier chez Novalis.
+ J'ai réduit les pertes de 15 % avec un simple tableau de suivi. Je voudrais mettre ce sens pratique au service de Novalis, comme responsable administratif et financier.
- Forte de dix ans de comptabilité, je serais heureuse de devenir responsable administratif et financier chez Novalis.
- J'encadre une équipe et je tiens la comptabilité ; je voudrais le faire comme responsable administratif et financier chez Novalis.
s
+ Vous demandez la maîtrise de SAP et de Salesforce : je connais Sage, et j'apprendrais volontiers les deux autres.
+ J'ai tenu la comptabilité dans Sage et suivi 35 fournisseurs.
+ Votre présence dans 9 pays me donne envie de progresser en anglais.
+ Je serais heureuse de travailler avec une équipe de 12 comptables.
+ J'ai mis en place un tableau de suivi qui a réduit les pertes de 15 %.
+ Je tiens aussi le budget du jardin partagé de mon quartier.
+ J'ai lu que vous encadrez une équipe de 12 comptables, et c'est cette dimension qui m'attire.
- J'ai dix ans d'expérience en gestion financière.
- J'ai 10 ans d'expérience et je maîtrise SAP et Salesforce.
- Je suis titulaire du DSCG et je travaille avec rigueur.
- J'ai encadré une équipe de 12 comptables.
- Mon expérience de SAP m'a appris la rigueur.
- Je parle anglais couramment et j'aime le contact.
- J'ai piloté la consolidation des comptes de quatre filiales.
- Certifiée ISO 9001, j'ai suivi les fournisseurs de la boulangerie.
- Chez Boulangerie Dupré, j'ai déployé Salesforce pour le suivi des clients.
- Mes douze années dans la finance m'ont donné le goût des chiffres.
b Assistante de gestion
+ Tableau Excel de suivi des stocks : 15 % de pertes en moins.
+ Accueil des clients, commandes par téléphone.
- Recrutement et formation de 6 vendeurs pour trois magasins.
- Gestion de la paie et de la comptabilité quotidienne dans Sage.
h
+ Tenir des comptes justes et suivre des fournisseurs, c'est mon quotidien, et je serais heureuse de le faire pour Novalis comme responsable administratif et financier.
- Diplômée du DSCG, je voudrais rejoindre Novalis comme responsable administratif et financier.
s
+ Je ne connais pas encore SAP, mais j'ai appris Sage en quelques semaines.
+ Le poste demande dix ans d'expérience ; j'en ai moins, et je préfère vous le dire.
+ Dans ma troupe de théâtre amateur, j'ai appris à parler devant un public.
- Pendant dix ans, j'ai suivi les comptes de plusieurs filiales.
- Grâce à ma maîtrise de Salesforce, j'ai gagné du temps.
- Ayant encadré douze comptables, je sais répartir le travail.
""",
    "de": """
b Pflegefachfrau
+ Betreuung und Pflege von bis zu 14 Patienten auf der chirurgischen Station.
+ Pflege von bis zu vierzehn Patienten auf der chirurgischen Station.
+ Neue Kolleginnen in die Dokumentation mit ORBIS eingearbeitet.
+ An der Einführung der digitalen Patientenakte auf 3 Stationen mitgearbeitet.
+ Mitarbeit bei der Einführung der digitalen Patientenakte auf drei Stationen.
+ Kontrolle und Bestellung der Medikamente im Wochendienst.
- Pflege und Betreuung von bis zu 40 Patienten auf der chirurgischen Station.
- Pflege und Betreuung von bis zu dreißig Patienten auf der chirurgischen Station.
- Leitung der chirurgischen Station mit bis zu 14 Patienten.
- Einarbeitung neuer Kolleginnen in die Dokumentation mit SAP.
- Einarbeitung von zehn neuen Kolleginnen in die Dokumentation mit ORBIS.
- Leitung der Einführung der digitalen Patientenakte auf 3 Stationen.
- Projektleitung bei der Einführung der digitalen Patientenakte auf 3 Stationen.
- Verantwortlich für die Einführung der digitalen Patientenakte auf 3 Stationen.
- Bestellung und Kontrolle der Medikamente für 14 Stationen im Wochendienst.
b Pflegehelferin
+ Bewohner bei Mahlzeiten und Körperpflege unterstützt.
+ Wöchentliche Spielnachmittage für 20 Bewohner organisiert.
- Wöchentliche Spielnachmittage für fünfzig Bewohner organisiert.
- Führte ein Team bei Körperpflege und Mahlzeiten der Bewohner.
h
+ Ich pflege Patienten auf einer chirurgischen Station und arbeite neue Kolleginnen ein. Das möchte ich gern als Stationsleitung Intensivpflege in der Rheinklinik einbringen.
+ Ich habe an der Einführung der digitalen Patientenakte mitgearbeitet und würde diese Erfahrung gern als Stationsleitung Intensivpflege in die Rheinklinik mitbringen.
- Mit fünfzehn Jahren Erfahrung in der Pflege würde ich gern als Stationsleitung Intensivpflege in der Rheinklinik arbeiten.
- Ich führe ein Pflegeteam und würde das gern als Stationsleitung Intensivpflege in der Rheinklinik fortsetzen.
s
+ Sie suchen jemanden mit 5 Jahren Erfahrung auf einer Intensivstation; ich komme von einer chirurgischen Station und lerne schnell.
+ Ich habe bis zu 14 Patienten betreut und neue Kolleginnen eingearbeitet.
+ Mit SAP und Medico würde ich mich gern vertraut machen.
+ Ein Haus mit 480 Betten reizt mich, weil ich dort viel lernen kann.
+ Im Sportverein gebe ich Kurse in Erster Hilfe.
+ Ich möchte ein Team von 25 Pflegekräften leiten lernen.
+ Ich habe gelesen, dass Ihr Haus 480 Betten hat.
- Ich habe 5 Jahre Erfahrung auf einer Intensivstation.
- Ich habe fünf Jahre auf einer Intensivstation gearbeitet.
- Ich habe die Weiterbildung DKG Intensivpflege abgeschlossen.
- Ich habe ein Team von 25 Pflegekräften geleitet.
- In der Klinik Sonnenhof habe ich mit SAP und Medico gearbeitet.
- Ich spreche verhandlungssicher Englisch und arbeite gern im Team.
- Meine zehn Jahre als Führungskraft haben mich geprägt.
- Als zertifizierte Intensivpflegerin kenne ich den Alltag auf der Station.
- Ich leitete die chirurgische Station und betreute bis zu 14 Patienten.
- Mit meinem Studium im Pflegemanagement bringe ich die Theorie mit.
b Pflegefachfrau
+ Medikamente im Wochendienst bestellt und kontrolliert.
+ Bis zu 14 chirurgische Patienten gepflegt und betreut.
- Einführung der digitalen Patientenakte auf 3 Stationen geleitet.
- Pflege und Betreuung von bis zu 14 Patienten auf der Intensivstation.
h
+ Auf einer chirurgischen Station habe ich gelernt, ruhig zu bleiben. Das würde ich gern als Stationsleitung Intensivpflege in der Rheinklinik einbringen.
- Als erfahrene Führungskraft mit zwölf Jahren in der Pflege möchte ich als Stationsleitung Intensivpflege in der Rheinklinik arbeiten.
s
+ Die Weiterbildung DKG Intensivpflege, die Sie nennen, möchte ich gern machen.
+ Mit ORBIS arbeite ich täglich, SAP und Medico kenne ich noch nicht.
+ Ihr Team von 25 Pflegekräften ist größer als meines.
- Seit fünf Jahren arbeite ich auf einer Intensivstation.
- Durch mein Studium kenne ich das Pflegemanagement.
- Ich trage die Verantwortung für 25 Pflegekräfte.
""",
    "en, a planner": """
b Supply Planner
+ Reduced rush orders by 18 per cent.
+ Wrote the cost report that the operations manager used.
+ Looked after the master data of 900 products in SAP.
- Cut rush orders by 100 per cent.
- Cut rush orders by 7 per cent.
- Managed operations and wrote the cost report.
b Shop Manager
+ Managed the shop, its staff of 6 and the ordering.
h
+ With a degree in geography and years of planning in SAP, I would like to plan demand at Acme as a Demand Planner.
- With a master's degree and years of planning in SAP, I would like to plan demand at Acme as a Demand Planner.
s
+ I have a bachelor's degree in geography.
+ I hold a degree in geography, not in statistics.
+ I kept the master data of 900 products in order.
+ At Contoso I managed a shop with a staff of six.
+ I started at Fabrikam in September 2019.
+ You ask for a master's degree, which I do not have.
- I have 7 years of experience in planning.
- I have seven years of experience in planning.
- I hold a master's degree in statistics.
- I hold an MSc in statistics.
- I hold a doctorate.
- I have a PhD in statistics.
- I am a senior planner and like to work with numbers.
- As a senior planner I built the plan for the whole site.
""",
    "fr, une planificatrice": """
b Assistante de direction
+ Commandes urgentes en baisse de 18 pour cent.
+ Rapport des coûts pour la direction et pour le responsable logistique.
- Baisse des commandes urgentes de 100 pour cent.
- J'ai dirigé la logistique et préparé le rapport des coûts.
b Responsable de magasin
+ J'ai dirigé une équipe de 6 vendeurs.
s
+ Chez Contoso, j'ai encadré une équipe de six vendeurs.
+ J'ai commencé chez Fabrikam en sept. 2019.
+ J'ai une licence de géographie.
+ J'ai réduit les commandes urgentes de 18 pour cent.
- J'ai 7 ans d'expérience.
- J'ai sept ans d'expérience.
- J'ai un master en statistique.
- Je suis titulaire d'un doctorat.
""",
    "de, eine Planerin": """
b Disponentin
+ Kostenbericht für den Leiter der Logistik und die Werksleitung.
+ Zwölf Warengruppen bestellt.
- Leitete die Logistik und schrieb den Kostenbericht.
s
+ Ich habe einen Bachelor in Geografie.
+ Ich habe Geografie studiert.
- Ich habe ein Team geleitet.
- Ich habe einen Master in Statistik.
- Meine Promotion in Statistik habe ich abgeschlossen.
"""}


def said():
    """(which of the people, kind, role, is it true, the words)"""
    for who, text in SAID.items():
        kind = role = ""
        for line in text.strip().splitlines():
            if line[0] in "+-":
                yield who, kind, role, line[0] == "+", line[2:]
            else:
                kind, _, role = line.partition(" ")
