# GCP + n8n Company Mailer Pipeline

This project gives you a self-hosted **n8n email automation pipeline** that you can run on:

- your **local machine** with Docker Compose
- a **Google Cloud Compute Engine VM**

It does all of this:

- reads a company/contact list from a normalized CSV file
- sends one email at a time
- waits **1 minute** between each email
- attaches the **same resume** to every email
- writes every sent email into a **validation file** (`data/sent_log.csv`)
- skips any email address that is already in the sent log

## Option A (no n8n): Simple CSV → SMTP script

If you don’t want to use n8n yet, you can send emails directly from a CSV via:

```bash
python3 scripts/send_company_emails.py --input data/mittelstand_recruiter_emails_simple.csv --dry-run --limit 3
python3 scripts/send_company_emails.py --input data/mittelstand_recruiter_emails_simple.csv --yes --limit 1
```

The script uses `templates/` and appends each successfully sent email to `data/sent_log.csv`.

## What you need to provide

You said you will provide the company file path later. This project is built so you only need to set:

1. the **input file path** (TXT / CSV / XLSX)
2. the **resume file path**
3. your **SMTP credentials** in n8n

---

## Folder structure

```text
gcp_n8n_company_mailer/
├── docker-compose.yml
├── .env.example
├── run_local.sh
├── README.md
├── deploy/
│   └── gcp_vm_setup.sh
├── data/
│   ├── companies.example.csv
│   └── sent_log.csv
├── n8n/
│   └── workflows/
│       └── company_mailer_workflow.json
├── scripts/
│   ├── init_validation.py
│   └── prepare_companies.py
└── templates/
    ├── general_email_body.txt
    └── general_email_subject.txt
```

---

## How the pipeline works

### Step 1: Prepare your company list

Run the helper script to convert your source file into a standard CSV that n8n reads.

Supported input formats:

- `.txt`
- `.csv`
- `.xlsx`

Expected final columns:

- `company_name`
- `contact_name`
- `email`
- `location`
- `job_title`
- `notes`

Example:

```bash
python3 scripts/prepare_companies.py \
  --input /absolute/path/to/your_companies.xlsx \
  --output data/companies_normalized.csv
```

If your input is TXT, the script supports these formats:

```text
company_name,contact_name,email,location,job_title,notes
Google,HR Team,careers@google.com,Munich,Data Scientist,Interested in ML roles
```

or pipe-separated:

```text
Google|HR Team|careers@google.com|Munich|Data Scientist|Interested in ML roles
```

or just email-only lines:

```text
careers@company.com
jobs@another.com
```

For email-only lines, missing fields are left blank.

---

### Step 2: Set your environment values

Copy the example file:

```bash
cp .env.example .env
```

Then edit `.env`.

Important values:

- `COMPANIES_FILE_PATH=/files/data/companies_normalized.csv`
- `SENT_LOG_PATH=/files/data/sent_log.csv`
- `RESUME_FILE_PATH=/files/resume/your_resume.pdf`
- `N8N_HOST=localhost`
- `NODES_EXCLUDE=[]`
- `N8N_RESTRICT_FILE_ACCESS_TO=/files`

---

### Step 3: Put your resume in the mounted folder

Create the folder and copy the resume:

```bash
mkdir -p resume
cp /absolute/path/to/your_resume.pdf resume/your_resume.pdf
```

Then make sure `.env` points to:

```env
RESUME_FILE_PATH=/files/resume/your_resume.pdf
```

---

### Step 4: Initialize the validation file

```bash
python3 scripts/init_validation.py --path data/sent_log.csv
```

This creates:

```csv
email
```

The workflow appends each successfully sent email address to this file.

---

### Step 5: Start n8n locally

```bash
bash run_local.sh
```

Then open:

```text
http://localhost:5678
```

---

### Step 6: Import the workflow into n8n

Import this file into n8n:

```text
n8n/workflows/company_mailer_workflow.json
```

After import:

1. open the **Send Email** node
2. create your SMTP credential
3. save the credential
4. activate the workflow if you want scheduled runs
5. or execute it manually for one run

---

## SMTP setup

The workflow uses n8n's **Send Email** node with SMTP credentials. n8n documents that the Send Email node uses SMTP credentials, supports attachments via binary data, and Gmail SMTP can be configured with `smtp.gmail.com` plus an app password. citeturn4view0turn0search8

For Gmail SMTP in n8n:

- Host: `smtp.gmail.com`
- Port: `465` for SSL or `587` for TLS
- User: your Gmail address
- Password: Gmail app password

---

## Schedule behavior

The workflow includes:

- a **Manual Trigger** for testing
- a **Schedule Trigger** for automatic runs
- a **Wait** node with **1 minute** between emails

n8n supports the Wait node for time intervals, including minutes, and production runs occur when the workflow is active. citeturn0search2turn2search3

Adjust the schedule directly inside the Schedule Trigger node after importing.

---

## Duplicate prevention

The workflow reads `data/sent_log.csv` before mailing. It compares the email addresses in the company file against the sent log and only sends to addresses not already present.

This means:

- already-sent email => skipped
- new email => sent and written to the log

---

## Local run summary

```bash
cp .env.example .env
python3 scripts/prepare_companies.py --input /path/to/input.xlsx --output data/companies_normalized.csv
python3 scripts/init_validation.py --path data/sent_log.csv
mkdir -p resume
cp /path/to/resume.pdf resume/your_resume.pdf
bash run_local.sh
```

Then import the workflow JSON in n8n.

---

## GCP deployment option

The simplest GCP option for this project is a **Compute Engine VM** running Docker Compose. Google Cloud documents running containers on Compute Engine and deploying containers on instances. citeturn0search3turn0search7

### Recommended VM

- Ubuntu 22.04 LTS
- e2-small or e2-medium
- 20 GB disk or more
- firewall rule for port `5678` only if you want browser access from outside

### Setup on the VM

Copy the project folder to the VM, then run:

```bash
chmod +x deploy/gcp_vm_setup.sh
./deploy/gcp_vm_setup.sh
```

Then:

```bash
cp .env.example .env
# edit .env
python3 scripts/init_validation.py --path data/sent_log.csv
sudo docker compose up -d
```

---

## Notes about n8n security and file access

This project intentionally uses:

- **Read/Write Files from Disk**
- **Execute Command**

Those are self-hosted-only features, and the Execute Command node is disabled by default in newer n8n unless enabled through configuration. n8n also restricts file access by default and recommends allowed paths for file nodes. citeturn1search0turn3search0turn3search2

That is why `.env.example` includes:

```env
NODES_EXCLUDE=[]
N8N_RESTRICT_FILE_ACCESS_TO=/files
```

Keep this instance private and only for your own use.

---

## General email template used in the workflow

Subject:

```text
Application for Opportunities at {{company_name}} – Pankaj Rathi
```

Body:

```text
Dear {{contact_name}},

I hope you are doing well.

My name is Pankaj Rathi, and I am reaching out to express my interest in opportunities at {{company_name}} in the {{location}} area. I have a background in machine learning, data analysis, deep learning, and computer vision, and I am keen to contribute my skills in a challenging role.

I have attached my resume for your review. I would be grateful if you could consider my profile for any relevant current or upcoming roles, especially those related to data science, machine learning, AI, or related engineering positions.

Thank you for your time and consideration. I would be happy to discuss my background further.

Best regards,
Pankaj Rathi
Email: rathipankaj24@gmail.com
Phone: +49 17668691669
Location: Erlangen, Germany
```

You can edit the templates in the `templates/` folder and also update the body text inside the workflow Code node.

---

## Troubleshooting

### Workflow can’t read files

Check:

- file exists inside mounted folder
- path in `.env` starts with `/files/...`
- `N8N_RESTRICT_FILE_ACCESS_TO=/files`

### Execute Command node not available

Check `.env` contains:

```env
NODES_EXCLUDE=[]
```

n8n documents that blocked nodes such as Execute Command can be enabled by adjusting `NODES_EXCLUDE`. citeturn3search1turn3search2

### Emails are not sending

Check:

- SMTP credential is configured in the Send Email node
- provider allows SMTP/app passwords
- sender email matches SMTP account

### Duplicate emails still happen

Check:

- `data/sent_log.csv` exists
- header is exactly `email`
- email values are lowercase or consistent

The workflow normalizes emails to lowercase before comparison.

---

## Customization you’ll likely do next

You said you will give the exact source file path later. When you do that, you only need to:

1. run `prepare_companies.py`
2. set the resume path in `.env`
3. import and run the workflow
