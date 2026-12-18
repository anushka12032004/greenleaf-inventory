# Git commits (the brief asks for "meaningful commits")
Do these in order, one commit each:
```
git init && git add .gitignore requirements.txt && git commit -m "chore: project setup and dependencies"
git add app/schema.sql app/database.py && git commit -m "feat: database schema with constraints and indexes"
git add app/utils.py app/models.py && git commit -m "feat: validation helpers, users and product logic"
git add app/__init__.py app/routes.py app/templates app/static && git commit -m "feat: login, roles, product pages"
git add seed_data.py && git commit -m "feat: seed script with 60 products and 700 sales"
git add app/pdf.py && git commit -m "feat: atomic billing with PDF and CSV bills"
git add app/reports.py && git commit -m "feat: pandas reports, KPIs, charts, forecast"
git add tests && git commit -m "test: 37 pytest tests with separate test database"
git add README.md docs CHANGELOG.md Dockerfile run.py && git commit -m "docs: README, ER diagram, report, Docker"
git branch -M main && git remote add origin https://github.com/anushka12032004/greenleaf-inventory.git && git push -u origin main
```
