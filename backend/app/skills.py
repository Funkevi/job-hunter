"""Tech-stack extraction: finds known skills in job descriptions and resumes.

Each entry is (canonical name, category, [aliases]). Aliases are matched case-insensitively
on word boundaries. Aliases starting with "re:" are raw regexes; "cs:" are case-sensitive regexes
(used for ambiguous short names such as Go, R and C).
"""
import re

SKILLS: list[tuple[str, str, list[str]]] = [
    # ---- Languages ----
    ("Python", "Language", ["python"]),
    ("Java", "Language", ["java"]),
    ("JavaScript", "Language", ["javascript", "ecmascript", "es6"]),
    ("TypeScript", "Language", ["typescript"]),
    ("C++", "Language", ["c++", "cpp"]),
    ("C#", "Language", ["c#", "csharp"]),
    ("C", "Language", [r"cs:(?<![\w+#.])C(?=\s*(?:,|/|\)|and\b|or\b|programming|language))", r"cs:(?<=[,/(] )C(?=[ ,/)])"]),
    ("Go", "Language", ["golang", r"cs:(?<![\w.])Go(?=\s*(?:,|/|\)|\(|lang|programming|developer|engineer|and\b|or\b))", r"cs:(?<=[,/(] )Go\b"]),
    ("Rust", "Language", ["rust"]),
    ("Kotlin", "Language", ["kotlin"]),
    ("Swift", "Language", [r"cs:\bSwift\b", "swiftui"]),
    ("Objective-C", "Language", ["objective-c", "objective c"]),
    ("Ruby", "Language", ["ruby"]),
    ("PHP", "Language", ["php"]),
    ("Scala", "Language", ["scala"]),
    ("R", "Language", [r"cs:(?<![\w.])R(?=\s*(?:,|/|\)|programming|language|studio|and\b|or\b))", r"cs:(?<=[,/(] )R\b", "rstudio"]),
    ("MATLAB", "Language", ["matlab"]),
    ("Dart", "Language", ["dart"]),
    ("Elixir", "Language", ["elixir"]),
    ("Perl", "Language", ["perl"]),
    ("Bash", "Language", ["bash", "shell scripting", "shell script"]),
    ("PowerShell", "Language", ["powershell"]),
    ("SQL", "Language", ["sql"]),
    ("Solidity", "Language", ["solidity"]),
    # ---- Frontend ----
    ("React", "Frontend", [r"re:react(?!\s*native)(?:\.?js)?", "reactjs"]),
    ("React Native", "Mobile", ["react native", "react-native"]),
    ("Next.js", "Frontend", ["next.js", "nextjs"]),
    ("Angular", "Frontend", ["angular", "angularjs"]),
    ("Vue", "Frontend", ["vue", "vue.js", "vuejs", "nuxt", "nuxt.js"]),
    ("Svelte", "Frontend", ["svelte", "sveltekit"]),
    ("Redux", "Frontend", ["redux"]),
    ("HTML", "Frontend", ["html", "html5"]),
    ("CSS", "Frontend", ["css", "css3", "scss", "sass"]),
    ("Tailwind CSS", "Frontend", ["tailwind", "tailwindcss"]),
    ("Bootstrap", "Frontend", ["bootstrap"]),
    ("jQuery", "Frontend", ["jquery"]),
    ("Webpack", "Frontend", ["webpack", "vite"]),
    # ---- Backend ----
    ("Node.js", "Backend", ["node.js", "nodejs", "node js"]),
    ("Express", "Backend", ["express.js", "expressjs", r"re:express(?=\s*(?:,|/|\)|framework|js))"]),
    ("NestJS", "Backend", ["nestjs", "nest.js"]),
    ("Django", "Backend", ["django"]),
    ("Flask", "Backend", ["flask"]),
    ("FastAPI", "Backend", ["fastapi"]),
    ("Spring Boot", "Backend", ["spring boot", "springboot", "spring framework", "spring mvc"]),
    ("Hibernate", "Backend", ["hibernate"]),
    (".NET", "Backend", [".net", "dotnet", "asp.net", ".net core"]),
    ("Ruby on Rails", "Backend", ["ruby on rails", "rails framework"]),
    ("Laravel", "Backend", ["laravel"]),
    ("GraphQL", "Backend", ["graphql"]),
    ("REST APIs", "Backend", ["rest api", "rest apis", "restful", "rest services"]),
    ("gRPC", "Backend", ["grpc"]),
    ("Microservices", "Backend", ["microservices", "micro-services", "microservice"]),
    ("WebSockets", "Backend", ["websocket", "websockets", "socket.io"]),
    # ---- Mobile ----
    ("Android", "Mobile", ["android"]),
    ("iOS", "Mobile", ["ios"]),
    ("Flutter", "Mobile", ["flutter"]),
    # ---- Databases ----
    ("PostgreSQL", "Database", ["postgresql", "postgres"]),
    ("MySQL", "Database", ["mysql"]),
    ("MongoDB", "Database", ["mongodb", "mongo"]),
    ("Redis", "Database", ["redis"]),
    ("SQLite", "Database", ["sqlite"]),
    ("Oracle DB", "Database", ["oracle database", "oracle db", "pl/sql", "plsql"]),
    ("SQL Server", "Database", ["sql server", "mssql", "t-sql"]),
    ("Cassandra", "Database", ["cassandra"]),
    ("DynamoDB", "Database", ["dynamodb"]),
    ("Elasticsearch", "Database", ["elasticsearch", "opensearch", "elk"]),
    ("Firebase", "Database", ["firebase", "firestore"]),
    ("Supabase", "Database", ["supabase"]),
    ("Neo4j", "Database", ["neo4j"]),
    ("Snowflake", "Data", ["snowflake"]),
    ("BigQuery", "Data", ["bigquery"]),
    ("Redshift", "Data", ["redshift"]),
    ("Databricks", "Data", ["databricks"]),
    # ---- Vector DBs ----
    ("Pinecone", "AI", ["pinecone"]),
    ("Weaviate", "AI", ["weaviate"]),
    ("Chroma", "AI", ["chromadb", "chroma db"]),
    ("FAISS", "AI", ["faiss"]),
    ("Milvus", "AI", ["milvus"]),
    ("Qdrant", "AI", ["qdrant"]),
    ("pgvector", "AI", ["pgvector"]),
    ("Vector Databases", "AI", ["vector database", "vector databases", "vector db", "vector store"]),
    # ---- AI / ML ----
    ("Machine Learning", "AI", ["machine learning", r"re:\bml\b"]),
    ("Deep Learning", "AI", ["deep learning", "neural network", "neural networks"]),
    ("NLP", "AI", ["nlp", "natural language processing"]),
    ("Computer Vision", "AI", ["computer vision", "opencv", "image processing"]),
    ("Generative AI", "AI", ["generative ai", "genai", "gen ai", "gen-ai"]),
    ("LLMs", "AI", ["llm", "llms", "large language model", "large language models"]),
    ("RAG", "AI", ["rag", "retrieval augmented generation", "retrieval-augmented generation"]),
    ("Prompt Engineering", "AI", ["prompt engineering", "prompting"]),
    ("AI Agents", "AI", ["ai agents", "agentic", "autonomous agents", "multi-agent"]),
    ("Fine-tuning", "AI", ["fine-tuning", "fine tuning", "finetuning", "lora", "qlora", "peft", "rlhf"]),
    ("Transformers", "AI", ["transformers", "transformer models", "bert", "gpt"]),
    ("PyTorch", "AI", ["pytorch", "torch"]),
    ("TensorFlow", "AI", ["tensorflow", "tf2"]),
    ("Keras", "AI", ["keras"]),
    ("JAX", "AI", ["jax"]),
    ("scikit-learn", "AI", ["scikit-learn", "sklearn", "scikit learn"]),
    ("XGBoost", "AI", ["xgboost", "lightgbm", "catboost"]),
    ("Hugging Face", "AI", ["hugging face", "huggingface"]),
    ("LangChain", "AI", ["langchain"]),
    ("LangGraph", "AI", ["langgraph"]),
    ("LlamaIndex", "AI", ["llamaindex", "llama index", "llama-index"]),
    ("OpenAI API", "AI", ["openai", "chatgpt", "gpt-4", "gpt-4o"]),
    ("Claude / Anthropic", "AI", ["anthropic", "claude"]),
    ("Gemini", "AI", ["gemini"]),
    ("Llama", "AI", ["llama", "llama 2", "llama 3", "mistral"]),
    ("vLLM", "AI", ["vllm", "tgi", "triton inference"]),
    ("ONNX", "AI", ["onnx", "tensorrt"]),
    ("MLOps", "AI", ["mlops", "ml ops", "llmops"]),
    ("MLflow", "AI", ["mlflow"]),
    ("Kubeflow", "AI", ["kubeflow"]),
    ("Weights & Biases", "AI", ["weights & biases", "wandb", "weights and biases"]),
    ("SageMaker", "AI", ["sagemaker"]),
    ("Vertex AI", "AI", ["vertex ai", "vertexai"]),
    ("Azure OpenAI", "AI", ["azure openai", "azure ai"]),
    ("Bedrock", "AI", ["aws bedrock", "amazon bedrock"]),
    ("YOLO", "AI", ["yolo", "yolov5", "yolov8"]),
    ("Reinforcement Learning", "AI", ["reinforcement learning"]),
    ("Recommender Systems", "AI", ["recommender systems", "recommendation systems", "recommendation engine"]),
    ("Time Series", "AI", ["time series", "forecasting"]),
    ("Statistics", "Data", ["statistics", "statistical", "hypothesis testing", "a/b testing"]),
    # ---- Data ----
    ("Pandas", "Data", ["pandas"]),
    ("NumPy", "Data", ["numpy"]),
    ("SciPy", "Data", ["scipy"]),
    ("Matplotlib", "Data", ["matplotlib", "seaborn", "plotly"]),
    ("Jupyter", "Data", ["jupyter", "notebooks"]),
    ("Apache Spark", "Data", ["pyspark", "apache spark", "spark sql", "spark streaming", r"re:\bspark(?=\s*[,/)])", r"re:(?<=[,/(] )spark\b"]),
    ("Hadoop", "Data", ["hadoop", "hdfs", "hive", "mapreduce"]),
    ("Kafka", "Data", ["kafka"]),
    ("Airflow", "Data", ["airflow"]),
    ("dbt", "Data", ["dbt"]),
    ("ETL", "Data", ["etl", "elt", "data pipeline", "data pipelines"]),
    ("Data Warehousing", "Data", ["data warehouse", "data warehousing", "data lake", "lakehouse"]),
    ("Power BI", "Data", ["power bi", "powerbi"]),
    ("Tableau", "Data", ["tableau"]),
    ("Looker", "Data", ["looker"]),
    ("Excel", "Data", ["ms excel", "microsoft excel", "advanced excel", r"re:\bexcel(?=\s*[,/)])", r"re:(?<=[,/(] )excel\b"]),
    # ---- Cloud ----
    ("AWS", "Cloud", ["aws", "amazon web services", "ec2", "s3", "lambda"]),
    ("Azure", "Cloud", ["azure", "microsoft azure"]),
    ("GCP", "Cloud", ["gcp", "google cloud", "google cloud platform"]),
    ("Serverless", "Cloud", ["serverless", "cloud functions"]),
    ("Vercel", "Cloud", ["vercel", "netlify"]),
    ("Heroku", "Cloud", ["heroku"]),
    # ---- DevOps ----
    ("Docker", "DevOps", ["docker", "containers", "containerization"]),
    ("Kubernetes", "DevOps", ["kubernetes", "k8s", "eks", "aks", "gke", "openshift"]),
    ("Helm", "DevOps", [r"re:(?<!the )\bhelm\b"]),
    ("Terraform", "DevOps", ["terraform"]),
    ("Ansible", "DevOps", ["ansible"]),
    ("Pulumi", "DevOps", ["pulumi"]),
    ("CloudFormation", "DevOps", ["cloudformation"]),
    ("Jenkins", "DevOps", ["jenkins"]),
    ("GitHub Actions", "DevOps", ["github actions"]),
    ("GitLab CI", "DevOps", ["gitlab ci", "gitlab-ci"]),
    ("CI/CD", "DevOps", ["ci/cd", "ci cd", "continuous integration", "continuous delivery", "continuous deployment"]),
    ("Argo CD", "DevOps", ["argocd", "argo cd", "gitops"]),
    ("Prometheus", "DevOps", ["prometheus"]),
    ("Grafana", "DevOps", ["grafana"]),
    ("Datadog", "DevOps", ["datadog"]),
    ("Linux", "DevOps", ["linux", "unix", "ubuntu", "centos", "rhel"]),
    ("Nginx", "DevOps", ["nginx"]),
    ("Networking", "DevOps", ["tcp/ip", "dns", "networking", "load balancing", "load balancer"]),
    ("Infrastructure as Code", "DevOps", ["infrastructure as code", r"re:\biac\b"]),
    ("SRE", "DevOps", ["site reliability", r"re:\bsre\b"]),
    # ---- Testing / QA ----
    ("Selenium", "QA", ["selenium", "webdriver"]),
    ("Cypress", "QA", ["cypress"]),
    ("Playwright", "QA", ["playwright"]),
    ("Appium", "QA", ["appium"]),
    ("JUnit", "QA", ["junit", "testng", "mockito"]),
    ("PyTest", "QA", ["pytest"]),
    ("Jest", "QA", ["jest", "mocha", "vitest"]),
    ("Postman", "QA", ["postman"]),
    ("JMeter", "QA", ["jmeter", "load testing", "performance testing", "k6", "locust"]),
    ("Cucumber", "QA", ["cucumber", "bdd", "gherkin"]),
    ("Test Automation", "QA", ["test automation", "automation testing", "automated testing"]),
    ("Manual Testing", "QA", ["manual testing", "test cases", "test plans"]),
    ("Unit Testing", "QA", ["unit testing", "unit tests", "tdd", "test-driven"]),
    # ---- Tools / practices ----
    ("Git", "Tools", ["git", "github", "gitlab", "bitbucket", "version control"]),
    ("Jira", "Tools", ["jira", "confluence"]),
    ("Agile", "Tools", ["agile", "scrum", "kanban"]),
    ("Data Structures & Algorithms", "CS", ["data structures", "algorithms", "dsa"]),
    ("OOP", "CS", ["oop", "object-oriented", "object oriented"]),
    ("System Design", "CS", ["system design", "distributed systems", "scalable systems", "scalability"]),
    ("Design Patterns", "CS", ["design patterns", "solid principles"]),
    ("Operating Systems", "CS", ["operating systems"]),
    ("DBMS", "CS", ["dbms", "database design", "data modeling", "data modelling"]),
    ("Security", "CS", ["cybersecurity", "application security", "owasp", "oauth", "jwt", "authentication"]),
    ("Blockchain", "CS", ["blockchain", "web3", "ethereum", "smart contracts"]),
    ("Embedded Systems", "CS", ["embedded systems", "embedded c", "firmware", "rtos", "microcontroller"]),
    ("Unity", "CS", ["unity3d", "unity engine", "unreal engine"]),
]

_BOUND_L = r"(?<![A-Za-z0-9])"
_BOUND_R = r"(?![A-Za-z0-9])"


def _compile(alias: str) -> re.Pattern:
    if alias.startswith("cs:"):
        return re.compile(alias[3:])
    if alias.startswith("re:"):
        return re.compile(alias[3:], re.IGNORECASE)
    return re.compile(_BOUND_L + re.escape(alias) + _BOUND_R, re.IGNORECASE)


_PATTERNS: list[tuple[str, list[re.Pattern]]] = [
    (name, [_compile(a) for a in aliases]) for name, _cat, aliases in SKILLS
]
SKILL_CATEGORY = {name: cat for name, cat, _ in SKILLS}
ALL_SKILLS = [name for name, _, _ in SKILLS]

# Skills too generic to count towards a "tech stack" match score.
SOFT_SKILLS = {"Agile", "Jira", "Excel", "Statistics"}


def extract_skills(text: str) -> list[str]:
    """Return canonical skill names found in text, in dictionary order."""
    if not text:
        return []
    found = []
    for name, patterns in _PATTERNS:
        if any(p.search(text) for p in patterns):
            found.append(name)
    return found


def match_score(job_skills: list[str], my_skills: list[str]) -> int | None:
    """Percentage of the job's (non-generic) required skills that the user has."""
    required = [s for s in job_skills if s not in SOFT_SKILLS] or list(job_skills)
    if not required or not my_skills:
        return None
    mine = {s.lower() for s in my_skills}
    have = sum(1 for s in required if s.lower() in mine)
    return round(100 * have / len(required))
