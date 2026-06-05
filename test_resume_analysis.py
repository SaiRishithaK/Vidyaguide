import sys, json
sys.path.append(r'C:\Users\Prateek\Vidyaguide')
from backend.routers_resume import _local_resume_analysis

sample = '''Experienced software engineer with 5 years in backend development. Worked on Python, Docker, AWS; led a small team and delivered multiple projects with measurable impact. Seeking senior backend roles.'''

print('--- Local analysis ---')
print(json.dumps(_local_resume_analysis(sample, 'Senior Backend Engineer'), indent=2))
