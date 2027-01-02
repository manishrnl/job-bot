import unittest
from unittest import mock
import urllib.error

from jobbot import jobpage


class TestJobPageExtraction(unittest.TestCase):
    def test_http_429_falls_back_to_browser(self):
        markup = """
        <html><head><title>Backend Engineer</title>
        <script type="application/ld+json">
        {"@context":"https://schema.org","@type":"JobPosting",
         "title":"Backend Engineer","hiringOrganization":{"name":"Example Co"},
         "description":"Build and maintain distributed backend services, APIs, databases, and event-driven systems. "}
        </script></head><body></body></html>
        """
        blocked = urllib.error.HTTPError(
            "https://jobs.example/123", 429, "Too Many Requests", {}, None)
        with mock.patch.object(jobpage, "_fetch_html", side_effect=blocked), \
                mock.patch.object(jobpage, "_fetch_html_with_browser",
                                  return_value=("https://jobs.example/123", markup)):
            result = jobpage.extract("https://jobs.example/123")

        self.assertEqual(result["title"], "Backend Engineer")
        self.assertEqual(result["company"], "Example Co")

    def test_extracts_linkedin_company_from_page_title(self):
        url = "https://www.linkedin.com/jobs/view/4483955402/"
        job = {
            "title": "Full Stack Developer at Ditansource — India | LinkedIn Jobs",
            "company": "",
            "jd": "Java, React, and Spring Boot role. " * 5,
        }
        with mock.patch("jobbot.platforms.linkedin_public.details", return_value=job):
            result = jobpage.extract(url)

        self.assertEqual(result["title"], "Full Stack Developer")
        self.assertEqual(result["company"], "Ditansource")

    def test_extracts_jsonld_job_posting_fields(self):
        markup = """
        <html><head><title>Open roles - Acme</title>
        <script type="application/ld+json">
        {"@context":"https://schema.org","@type":"JobPosting",
         "title":"Java Engineer",
         "identifier":{"@type":"PropertyValue","name":"Acme","value":"ACME-417"},
         "jobLocation":{"@type":"Place","address":{"addressLocality":"Sydney","addressCountry":"Australia"}},
         "hiringOrganization":{"@type":"Organization","name":"Acme Systems"},
         "description":"<p>Build and maintain Java and Spring Boot services for customers. Collaborate with engineering teams to design reliable APIs and improve production systems.</p>"}
        </script></head><body><main>Page content</main></body></html>
        """
        with mock.patch.object(jobpage, "_fetch_html", return_value=("https://jobs.example/123", markup)):
            result = jobpage.extract("https://jobs.example/123")

        self.assertEqual(result["title"], "Java Engineer")
        self.assertEqual(result["company"], "Acme Systems")
        self.assertEqual(result["company_job_id"], "ACME-417")
        self.assertEqual(result["location"], "Sydney, Australia")
        self.assertIn("Spring Boot", result["jd"])
        self.assertEqual(result["url"], "https://jobs.example/123")

    def test_uses_open_graph_fields_when_jsonld_is_missing(self):
        description = "Java backend developer building Spring Boot services and REST APIs. " * 4
        markup = (
            '<html><head><meta property="og:title" content="Backend Developer">'
            '<meta property="og:site_name" content="Example Co">'
            f'<meta property="og:description" content="{description}"></head><body></body></html>'
        )
        with mock.patch.object(jobpage, "_fetch_html", return_value=("https://example.com/job", markup)):
            result = jobpage.extract("https://example.com/job")

        self.assertEqual(result["title"], "Backend Developer")
        self.assertEqual(result["company"], "Example Co")
        self.assertIn("REST APIs", result["jd"])

    def test_missing_title_does_not_discard_a_job_description(self):
        description = "Build and maintain cloud services, APIs, and distributed systems. " * 4
        markup = (
            '<html><head><meta property="og:description" '
            f'content="{description}"></head><body></body></html>'
        )
        with mock.patch.object(jobpage, "_fetch_html", return_value=("https://jobs.example/job", markup)):
            result = jobpage.extract("https://jobs.example/job")

        self.assertEqual(result["title"], "")
        self.assertIn("distributed systems", result["jd"])

    def test_reports_when_page_has_no_full_job_description(self):
        markup = '<html><head><title>Java Engineer</title></head><body>Log in</body></html>'
        with mock.patch.object(jobpage, "_fetch_html", return_value=("https://example.com/job", markup)):
            with self.assertRaisesRegex(ValueError, "pass --jd"):
                jobpage.extract("https://example.com/job")


if __name__ == "__main__":
    unittest.main()