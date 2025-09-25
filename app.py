import logging
import os
import random
import sqlite3
import time
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

import requests
from bs4 import BeautifulSoup
from flask import Flask, render_template, request, jsonify

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-this'


@dataclass
class JobPosting:
    title: str
    company: str
    location: str
    description: str
    url: str
    salary: str = ""
    posted_date: str = ""


@dataclass
class PropertyListing:
    title: str
    price: str
    location: str
    bedrooms: str
    bathrooms: str
    description: str
    url: str
    posted_date: str = ""


class DatabaseManager:
    def __init__(self, db_name='scraper.db'):
        self.db_name = db_name
        self.init_database()

    def init_database(self):
        """Initialize database tables"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()

        # Create jobs table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                company TEXT NOT NULL,
                location TEXT NOT NULL,
                description TEXT,
                url TEXT UNIQUE,
                salary TEXT,
                posted_date TEXT,
                scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Create properties table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS properties (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                price TEXT NOT NULL,
                location TEXT NOT NULL,
                bedrooms TEXT,
                bathrooms TEXT,
                description TEXT,
                url TEXT UNIQUE,
                posted_date TEXT,
                scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Create scrape_history table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS scrape_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                scrape_type TEXT NOT NULL,
                source_url TEXT NOT NULL,
                items_found INTEGER,
                success BOOLEAN,
                error_message TEXT,
                scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        conn.commit()
        conn.close()

    def save_job(self, job: JobPosting):
        """Save job posting to database"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()

        try:
            cursor.execute('''
                INSERT OR REPLACE INTO jobs 
                (title, company, location, description, url, salary, posted_date)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (job.title, job.company, job.location, job.description,
                  job.url, job.salary, job.posted_date))
            conn.commit()
            return True
        except sqlite3.Error as e:
            logger.error(f"Error saving job: {e}")
            return False
        finally:
            conn.close()

    def save_property(self, prop: PropertyListing):
        """Save property listing to database"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()

        try:
            cursor.execute('''
                INSERT OR REPLACE INTO properties 
                (title, price, location, bedrooms, bathrooms, description, url, posted_date)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (prop.title, prop.price, prop.location, prop.bedrooms,
                  prop.bathrooms, prop.description, prop.url, prop.posted_date))
            conn.commit()
            return True
        except sqlite3.Error as e:
            logger.error(f"Error saving property: {e}")
            return False
        finally:
            conn.close()

    def get_jobs(self, limit=50):
        """Retrieve jobs from database"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()

        cursor.execute('''
            SELECT title, company, location, description, url, salary, posted_date, scraped_at
            FROM jobs ORDER BY scraped_at DESC LIMIT ?
        ''', (limit,))

        jobs = cursor.fetchall()
        conn.close()
        return jobs

    def get_properties(self, limit=50):
        """Retrieve properties from database"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()

        cursor.execute('''
            SELECT title, price, location, bedrooms, bathrooms, description, url, posted_date, scraped_at
            FROM properties ORDER BY scraped_at DESC LIMIT ?
        ''', (limit,))

        properties = cursor.fetchall()
        conn.close()
        return properties

    def save_scrape_history(self, scrape_type, source_url, items_found, success, error_message=None):
        """Save scraping history"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()

        cursor.execute('''
            INSERT INTO scrape_history 
            (scrape_type, source_url, items_found, success, error_message)
            VALUES (?, ?, ?, ?, ?)
        ''', (scrape_type, source_url, items_found, success, error_message))

        conn.commit()
        conn.close()


class WebScraper:
    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })

    def get_page_content(self, url: str, delay: tuple = (1, 3)) -> Optional[BeautifulSoup]:
        """Fetch page content with random delay"""
        try:
            # Random delay to be respectful
            time.sleep(random.uniform(delay[0], delay[1]))

            response = self.session.get(url, timeout=10)
            response.raise_for_status()

            return BeautifulSoup(response.content, 'html.parser')
        except requests.RequestException as e:
            logger.error(f"Error fetching {url}: {e}")
            return None

    def scrape_indeed_jobs(self, search_term: str, location: str = "", pages: int = 1) -> List[JobPosting]:
        """Scrape jobs from Indeed (example implementation)"""
        jobs = []
        base_url = "https://www.indeed.com/jobs"

        for page in range(pages):
            params = {
                'q': search_term,
                'l': location,
                'start': page * 10
            }

            # Build URL manually for this example
            url = f"{base_url}?q={search_term.replace(' ', '+')}&l={location.replace(' ', '+')}&start={page * 10}"

            soup = self.get_page_content(url)
            if not soup:
                continue

            # Example selectors (these would need to be updated based on actual site structure)
            job_cards = soup.find_all('div', {'class': 'job_seen_beacon'}) or soup.find_all('div',
                                                                                            class_='slider_container')

            for card in job_cards[:5]:  # Limit to prevent overwhelming
                try:
                    # Extract job details (simplified example)
                    title_elem = card.find('h2', class_='jobTitle') or card.find('a', {'data-jk': True})
                    title = title_elem.get_text(strip=True) if title_elem else "No title found"

                    company_elem = card.find('span', class_='companyName') or card.find('div', class_='companyName')
                    company = company_elem.get_text(strip=True) if company_elem else "Company not specified"

                    location_elem = card.find('div', class_='companyLocation')
                    job_location = location_elem.get_text(strip=True) if location_elem else location

                    # Create job posting
                    job = JobPosting(
                        title=title,
                        company=company,
                        location=job_location,
                        description="Description would be extracted from detail page",
                        url=url,
                        posted_date=datetime.now().strftime('%Y-%m-%d')
                    )

                    jobs.append(job)

                except Exception as e:
                    logger.error(f"Error parsing job card: {e}")
                    continue

        return jobs

    def scrape_sample_properties(self, location: str = "", pages: int = 1) -> List[PropertyListing]:
        """Generate sample property listings (since real estate sites are heavily protected)"""
        properties = []

        # Sample data for demonstration
        sample_properties = [
            {
                'title': f'Beautiful 3BR House in {location or "Downtown"}',
                'price': '$450,000',
                'location': location or 'Downtown Area',
                'bedrooms': '3',
                'bathrooms': '2',
                'description': 'Spacious family home with modern amenities and great location.'
            },
            {
                'title': f'Modern 2BR Apartment in {location or "City Center"}',
                'price': '$2,200/month',
                'location': location or 'City Center',
                'bedrooms': '2',
                'bathrooms': '1',
                'description': 'Luxury apartment with city views and premium finishes.'
            },
            {
                'title': f'Cozy 1BR Studio in {location or "Suburbs"}',
                'price': '$1,500/month',
                'location': location or 'Suburban Area',
                'bedrooms': '1',
                'bathrooms': '1',
                'description': 'Perfect starter home or investment property.'
            }
        ]

        for i, prop_data in enumerate(sample_properties):
            if i >= pages * 3:  # Limit results
                break

            prop = PropertyListing(
                title=prop_data['title'],
                price=prop_data['price'],
                location=prop_data['location'],
                bedrooms=prop_data['bedrooms'],
                bathrooms=prop_data['bathrooms'],
                description=prop_data['description'],
                url=f"https://example-realestate.com/property/{i + 1}",
                posted_date=datetime.now().strftime('%Y-%m-%d')
            )

            properties.append(prop)

        return properties


# Initialize database and scraper
db_manager = DatabaseManager()
scraper = WebScraper(db_manager)


# Flask Routes
@app.route('/')
def index():
    """Main dashboard"""
    recent_jobs = db_manager.get_jobs(limit=10)
    recent_properties = db_manager.get_properties(limit=10)

    return render_template('index.html',
                           jobs=recent_jobs,
                           properties=recent_properties)


@app.route('/jobs')
def jobs():
    """Jobs listing page"""
    all_jobs = db_manager.get_jobs(limit=100)
    return render_template('jobs.html', jobs=all_jobs)


@app.route('/properties')
def properties():
    """Properties listing page"""
    all_properties = db_manager.get_properties(limit=100)
    return render_template('properties.html', properties=all_properties)


@app.route('/scrape')
def scrape_page():
    """Scraping control page"""
    return render_template('scrape.html')


@app.route('/api/scrape/jobs', methods=['POST'])
def api_scrape_jobs():
    """API endpoint to scrape jobs"""
    data = request.get_json()
    search_term = data.get('search_term', 'python developer')
    location = data.get('location', '')
    pages = min(int(data.get('pages', 1)), 3)  # Limit to 3 pages

    try:
        jobs = scraper.scrape_indeed_jobs(search_term, location, pages)

        # Save jobs to database
        saved_count = 0
        for job in jobs:
            if db_manager.save_job(job):
                saved_count += 1

        db_manager.save_scrape_history('jobs', f"Indeed - {search_term}",
                                       saved_count, True)

        return jsonify({
            'success': True,
            'message': f'Successfully scraped {saved_count} jobs',
            'count': saved_count
        })

    except Exception as e:
        error_msg = str(e)
        db_manager.save_scrape_history('jobs', f"Indeed - {search_term}",
                                       0, False, error_msg)

        return jsonify({
            'success': False,
            'message': f'Error scraping jobs: {error_msg}'
        }), 500


@app.route('/api/scrape/properties', methods=['POST'])
def api_scrape_properties():
    """API endpoint to scrape properties"""
    data = request.get_json()
    location = data.get('location', '')
    pages = min(int(data.get('pages', 1)), 3)  # Limit to 3 pages

    try:
        properties = scraper.scrape_sample_properties(location, pages)

        # Save properties to database
        saved_count = 0
        for prop in properties:
            if db_manager.save_property(prop):
                saved_count += 1

        db_manager.save_scrape_history('properties', f"Sample Properties - {location}",
                                       saved_count, True)

        return jsonify({
            'success': True,
            'message': f'Successfully scraped {saved_count} properties',
            'count': saved_count
        })

    except Exception as e:
        error_msg = str(e)
        db_manager.save_scrape_history('properties', f"Sample Properties - {location}",
                                       0, False, error_msg)

        return jsonify({
            'success': False,
            'message': f'Error scraping properties: {error_msg}'
        }), 500


# HTML Templates (embedded for completeness)
@app.before_request
def create_templates():
    """Create template files"""
    templates_dir = 'templates'
    if not os.path.exists(templates_dir):
        os.makedirs(templates_dir)

    # Base template
    base_template = '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}Web Scraper{% endblock %}</title>
    <link href="https://cdnjs.cloudflare.com/ajax/libs/tailwindcss/2.2.19/tailwind.min.css" rel="stylesheet">
    <script src="https://cdnjs.cloudflare.com/ajax/libs/alpinejs/2.3.0/alpine-ie11.min.js" defer></script>
</head>
<body class="bg-gray-100">
    <nav class="bg-blue-600 text-white p-4">
        <div class="container mx-auto flex justify-between items-center">
            <h1 class="text-xl font-bold">Web Scraper</h1>
            <div class="space-x-4">
                <a href="/" class="hover:underline">Dashboard</a>
                <a href="/jobs" class="hover:underline">Jobs</a>
                <a href="/properties" class="hover:underline">Properties</a>
                <a href="/scrape" class="hover:underline">Scrape</a>
            </div>
        </div>
    </nav>

    <div class="container mx-auto p-4">
        {% block content %}{% endblock %}
    </div>
</body>
</html>
    '''

    with open(os.path.join(templates_dir, 'base.html'), 'w') as f:
        f.write(base_template)


if __name__ == '__main__':
    print("Starting Web Scraper Application...")
    print("Dashboard: http://127.0.0.1:5000/")
    print("Jobs: http://127.0.0.1:5000/jobs")
    print("Properties: http://127.0.0.1:5000/properties")
    print("Scraper: http://127.0.0.1:5000/scrape")

    app.run(debug=True, host='127.0.0.1', port=5000)