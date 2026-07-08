# KRINGROUP PORTAL v2

Modern project management dashboard based on boss feedback.

## Login
- Email: `admin@kringroup.com`
- Password: `admin123`

## Main features
- Project Management Dashboard
- Total Projects, Active, Completed, High Priority, Delayed
- Organization sorting: Army, Navy, Air Force, Police, Government, Private Company, Other
- Project critical info: project name, contract number, value, timeline, stakeholder/client
- Priority and status filtering
- Progress percentage for every project
- QR code generated for every project
- Edit/delete projects
- File uploads
- Bulletin board
- Calendar and reports
- Modern clean UI: dark sidebar, blue accents, white cards

## Run locally
```bash
python -m pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

## Railway
Upload ALL files and folders to GitHub:
- app.py
- requirements.txt
- Procfile
- runtime.txt
- templates/
- static/
- uploads/

Then deploy from GitHub on Railway and Generate Domain in service Settings > Networking.

Optional Railway variable:
- `PUBLIC_BASE_URL=https://your-railway-url.up.railway.app`
