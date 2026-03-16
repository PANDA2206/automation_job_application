# Import notes for the n8n workflow

After importing `company_mailer_workflow.json` into n8n:

1. Open **Send Email** node.
2. Create a new SMTP credential.
3. Save the node.
4. Confirm these paths exist inside the container:
   - `/files/data/companies_normalized.csv`
   - `/files/data/sent_log.csv`
   - `/files/resume/your_resume.pdf`
5. Test with **Manual Trigger** first.
6. Activate the workflow when you are ready for scheduled runs.

## If import fields need a quick adjustment

n8n updates node parameter schemas over time. If one of the file nodes shows a parameter warning after import, open the node and set:

- **Read Companies CSV** → Read file from `{{$env.COMPANIES_FILE_PATH}}`
- **Read Sent Log** → Read file from `{{$env.SENT_LOG_PATH}}`
- **Read Resume** → Read file from `{{$env.RESUME_FILE_PATH}}`
- **Extract Companies** → CSV mode
- **Extract Sent Log** → CSV mode
- **Wait 1 Minute** → 1 minute

The workflow logic itself is already laid out.
