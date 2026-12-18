import logging
import os

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import (
    AIEvaluation,
    AIEvaluationStatus,
    Problem,
    ProblemDifficulty,
    ProgrammingLanguage,
    ScoringMode,
    Submission,
    SubmissionStatus,
    SubmissionTestResult,
    SubmissionVerdict,
    TestCase,
    TestCaseApprovalStatus,
    TestCaseSource,
    User,
    UserRole,
)

logger = logging.getLogger(__name__)

_PROBLEMS_DATA = [
    {
        "title": "Sum of Two Integers",
        "slug": "sum-of-two-integers",
        "difficulty": ProblemDifficulty.EASY,
        "description": "Given two integers a and b, output their sum a + b.",
        "constraints": "-10^9 <= a, b <= 10^9",
        "input_format": "A single line containing two space-separated integers a and b.",
        "output_format": "A single integer representing a + b.",
        "examples": [{"input": "3 5", "output": "8", "explanation": "3 + 5 = 8"}],
        "cases": [
            ("3 5", "8", False),
            ("-10 4", "-6", False),
            ("0 0", "0", True),
            ("1000000000 1000000000", "2000000000", True),
            ("-1000000000 -1000000000", "-2000000000", True),
            ("42 -42", "0", True),
            ("123456 654321", "777777", True),
            ("-999 1", "-998", True),
            ("100 250", "350", True),
            ("-50 -75", "-125", True),
        ],
        "python_ref": "a, b = map(int, input().split())\nprint(a + b)\n",
        "cpp_ref": "#include <iostream>\nusing namespace std;\nint main(){ long long a,b; cin>>a>>b; cout<<a+b<<'\\n'; }\n",
        "java_ref": "import java.util.*;\npublic class Main{ public static void main(String[] args){ Scanner sc=new Scanner(System.in); System.out.println(sc.nextLong()+sc.nextLong()); }}\n",
    },
    {
        "title": "Even or Odd",
        "slug": "even-or-odd",
        "difficulty": ProblemDifficulty.EASY,
        "description": "Given an integer n, print EVEN if n is even, otherwise print ODD.",
        "constraints": "-10^9 <= n <= 10^9",
        "input_format": "A single integer n.",
        "output_format": "EVEN or ODD.",
        "examples": [{"input": "4", "output": "EVEN", "explanation": "4 is divisible by 2."}],
        "cases": [
            ("4", "EVEN", False),
            ("7", "ODD", False),
            ("0", "EVEN", True),
            ("-2", "EVEN", True),
            ("-9", "ODD", True),
            ("1000000000", "EVEN", True),
            ("999999999", "ODD", True),
            ("1", "ODD", True),
            ("-1", "ODD", True),
            ("256", "EVEN", True),
        ],
        "python_ref": "n = int(input())\nprint('EVEN' if n % 2 == 0 else 'ODD')\n",
        "cpp_ref": "#include <iostream>\nusing namespace std;\nint main(){ long long n; cin>>n; cout<<(n%2==0?\"EVEN\":\"ODD\")<<'\\n'; }\n",
        "java_ref": "import java.util.*;\npublic class Main{ public static void main(String[] args){ Scanner sc=new Scanner(System.in); long n=sc.nextLong(); System.out.println(n%2==0?\"EVEN\":\"ODD\"); }}\n",
    },
    {
        "title": "Maximum of Array",
        "slug": "maximum-of-array",
        "difficulty": ProblemDifficulty.EASY,
        "description": "Given n integers, find and print the maximum value.",
        "constraints": "1 <= n <= 10^5, -10^9 <= a_i <= 10^9",
        "input_format": "First line: n. Second line: n space-separated integers.",
        "output_format": "Single integer: the maximum element.",
        "examples": [{"input": "5\n1 9 3 7 2", "output": "9", "explanation": "9 is largest."}],
        "cases": [
            ("5\n1 9 3 7 2", "9", False),
            ("3\n-5 -2 -8", "-2", False),
            ("1\n42", "42", True),
            ("4\n0 0 0 0", "0", True),
            ("6\n10 20 30 40 50 60", "60", True),
            ("6\n60 50 40 30 20 10", "60", True),
            ("5\n-1000000000 -999999999 -1000000001 -500 -1", "-1", True),
            ("4\n100 100 99 100", "100", True),
            ("2\n-10 10", "10", True),
            ("3\n7 7 7", "7", True),
        ],
        "python_ref": "n = int(input())\narr = list(map(int, input().split()))\nprint(max(arr))\n",
        "cpp_ref": "#include <iostream>\nusing namespace std;\nint main(){ int n; cin>>n; long long mx,x; cin>>mx; for(int i=1;i<n;i++){cin>>x; if(x>mx)mx=x;} cout<<mx<<'\\n'; }\n",
        "java_ref": "import java.util.*;\npublic class Main{ public static void main(String[] args){ Scanner sc=new Scanner(System.in); int n=sc.nextInt(); long mx=sc.nextLong(); for(int i=1;i<n;i++) mx=Math.max(mx,sc.nextLong()); System.out.println(mx); }}\n",
    },
    {
        "title": "Palindrome Check",
        "slug": "palindrome-check",
        "difficulty": ProblemDifficulty.EASY,
        "description": "Given a lowercase string s, output YES if it is a palindrome, else NO.",
        "constraints": "1 <= |s| <= 10^5",
        "input_format": "A single string s.",
        "output_format": "YES or NO.",
        "examples": [{"input": "racecar", "output": "YES", "explanation": "Reads same forwards and backwards."}],
        "cases": [
            ("racecar", "YES", False),
            ("hello", "NO", False),
            ("a", "YES", True),
            ("aa", "YES", True),
            ("ab", "NO", True),
            ("madam", "YES", True),
            ("noon", "YES", True),
            ("abcba", "YES", True),
            ("abcca", "NO", True),
            ("level", "YES", True),
        ],
        "python_ref": "s = input().strip()\nprint('YES' if s == s[::-1] else 'NO')\n",
        "cpp_ref": "#include <iostream>\n#include <algorithm>\nusing namespace std;\nint main(){ string s; cin>>s; string r=s; reverse(r.begin(),r.end()); cout<<(s==r?\"YES\":\"NO\")<<'\\n'; }\n",
        "java_ref": "import java.util.*;\npublic class Main{ public static void main(String[] args){ Scanner sc=new Scanner(System.in); String s=sc.next(); String r=new StringBuilder(s).reverse().toString(); System.out.println(s.equals(r)?\"YES\":\"NO\"); }}\n",
    },
    {
        "title": "Fibonacci Number",
        "slug": "fibonacci-number",
        "difficulty": ProblemDifficulty.EASY,
        "description": "Compute the n-th Fibonacci number where F(0)=0, F(1)=1, F(n)=F(n-1)+F(n-2).",
        "constraints": "0 <= n <= 50",
        "input_format": "A single integer n.",
        "output_format": "F(n).",
        "examples": [{"input": "6", "output": "8", "explanation": "0, 1, 1, 2, 3, 5, 8."}],
        "cases": [
            ("6", "8", False),
            ("0", "0", False),
            ("1", "1", True),
            ("2", "1", True),
            ("3", "2", True),
            ("5", "5", True),
            ("10", "55", True),
            ("20", "6765", True),
            ("30", "832040", True),
            ("40", "102334155", True),
        ],
        "python_ref": "n = int(input())\na, b = 0, 1\nfor _ in range(n):\n    a, b = b, a + b\nprint(a)\n",
        "cpp_ref": "#include <iostream>\nusing namespace std;\nint main(){ int n; cin>>n; long long a=0,b=1; while(n--){ long long c=a+b; a=b; b=c; } cout<<a<<'\\n'; }\n",
        "java_ref": "import java.util.*;\npublic class Main{ public static void main(String[] args){ Scanner sc=new Scanner(System.in); int n=sc.nextInt(); long a=0,b=1; while(n-->0){ long c=a+b; a=b; b=c; } System.out.println(a); }}\n",
    },
    {
        "title": "Binary Search Target",
        "slug": "binary-search-target",
        "difficulty": ProblemDifficulty.MEDIUM,
        "description": "Given a sorted array of n distinct integers and a target x, print its 0-based index or -1.",
        "constraints": "1 <= n <= 10^5",
        "input_format": "Line 1: n and x. Line 2: n sorted integers.",
        "output_format": "0-based index or -1.",
        "examples": [{"input": "5 7\n1 3 5 7 9", "output": "3", "explanation": "7 is at index 3."}],
        "cases": [
            ("5 7\n1 3 5 7 9", "3", False),
            ("4 6\n1 3 5 7", "-1", False),
            ("1 10\n10", "0", True),
            ("1 5\n10", "-1", True),
            ("5 1\n1 2 3 4 5", "0", True),
            ("5 5\n1 2 3 4 5", "4", True),
            ("6 -5\n-10 -5 0 5 10 15", "1", True),
            ("6 15\n-10 -5 0 5 10 15", "5", True),
            ("4 2\n1 3 5 7", "-1", True),
            ("3 0\n-1 0 1", "1", True),
        ],
        "python_ref": "n, x = map(int, input().split())\narr = list(map(int, input().split()))\nlo, hi = 0, n - 1\nans = -1\nwhile lo <= hi:\n    mid = (lo + hi) // 2\n    if arr[mid] == x:\n        ans = mid\n        break\n    if arr[mid] < x:\n        lo = mid + 1\n    else:\n        hi = mid - 1\nprint(ans)\n",
        "cpp_ref": "#include <iostream>\n#include <vector>\nusing namespace std;\nint main(){ int n; long long x; cin>>n>>x; vector<long long>a(n); for(int i=0;i<n;i++)cin>>a[i]; int l=0,r=n-1,ans=-1; while(l<=r){ int m=l+(r-l)/2; if(a[m]==x){ans=m;break;} if(a[m]<x)l=m+1; else r=m-1; } cout<<ans<<'\\n'; }\n",
        "java_ref": "import java.util.*;\npublic class Main{ public static void main(String[] args){ Scanner sc=new Scanner(System.in); int n=sc.nextInt(); long x=sc.nextLong(); long[] a=new long[n]; for(int i=0;i<n;i++)a[i]=sc.nextLong(); int l=0,r=n-1,ans=-1; while(l<=r){ int m=l+(r-l)/2; if(a[m]==x){ans=m;break;} if(a[m]<x)l=m+1; else r=m-1; } System.out.println(ans); }}\n",
    },
    {
        "title": "Valid Parentheses",
        "slug": "valid-parentheses",
        "difficulty": ProblemDifficulty.MEDIUM,
        "description": "Given a string containing (), [], {}, determine if brackets are validly balanced (YES or NO).",
        "constraints": "1 <= |s| <= 10^5",
        "input_format": "A single bracket string s.",
        "output_format": "YES or NO.",
        "examples": [{"input": "{[()]}", "output": "YES", "explanation": "Properly nested."}],
        "cases": [
            ("{[()]}", "YES", False),
            ("([)]", "NO", False),
            ("()", "YES", True),
            ("()[]{}", "YES", True),
            ("(", "NO", True),
            (")", "NO", True),
            ("{[]}", "YES", True),
            ("((()))", "YES", True),
            ("(()", "NO", True),
            ("][", "NO", True),
        ],
        "python_ref": "s = input().strip()\nst = []\npairs = {')': '(', ']': '[', '}': '{'}\nok = True\nfor ch in s:\n    if ch in '([{':\n        st.append(ch)\n    elif not st or st.pop() != pairs.get(ch):\n        ok = False\n        break\nprint('YES' if ok and not st else 'NO')\n",
        "cpp_ref": "#include <iostream>\n#include <stack>\nusing namespace std;\nint main(){ string s; cin>>s; stack<char> st; bool ok=true; for(char c:s){ if(c=='('||c=='['||c=='{')st.push(c); else{ if(st.empty()){ok=false;break;} char t=st.top(); st.pop(); if((c==')'&&t!='(')||(c==']'&&t!='[')||(c=='}'&&t!='{')){ok=false;break;} } } cout<<((ok&&st.empty())?\"YES\":\"NO\")<<'\\n'; }\n",
        "java_ref": "import java.util.*;\npublic class Main{ public static void main(String[] args){ Scanner sc=new Scanner(System.in); String s=sc.next(); Deque<Character> st=new ArrayDeque<>(); boolean ok=true; for(char c:s.toCharArray()){ if(c=='('||c=='['||c=='{')st.push(c); else{ if(st.isEmpty()){ok=false;break;} char t=st.pop(); if((c==')'&&t!='(')||(c==']'&&t!='[')||(c=='}'&&t!='{')){ok=false;break;} } } System.out.println((ok&&st.isEmpty())?\"YES\":\"NO\"); }}\n",
    },
    {
        "title": "Two Sum Indices",
        "slug": "two-sum-indices",
        "difficulty": ProblemDifficulty.MEDIUM,
        "description": "Given n integers and target T, print 0-based indices i < j such that a[i] + a[j] == T, or -1 -1.",
        "constraints": "2 <= n <= 10^5",
        "input_format": "Line 1: n T. Line 2: n integers.",
        "output_format": "Two space-separated integers i j.",
        "examples": [{"input": "4 9\n2 7 11 15", "output": "0 1", "explanation": "2 + 7 = 9."}],
        "cases": [
            ("4 9\n2 7 11 15", "0 1", False),
            ("3 6\n3 2 4", "1 2", False),
            ("2 6\n3 3", "0 1", True),
            ("4 10\n1 2 3 4", "-1 -1", True),
            ("5 0\n-3 4 3 90 1", "0 2", True),
            ("4 8\n1 4 4 9", "1 2", True),
            ("3 5\n5 0 2", "0 1", True),
            ("4 -1\n-5 4 2 1", "0 1", True),
            ("3 100\n50 25 50", "0 2", True),
            ("2 1\n1 2", "-1 -1", True),
        ],
        "python_ref": "n, target = map(int, input().split())\narr = list(map(int, input().split()))\nseen = {}\nans = (-1, -1)\nfor i, val in enumerate(arr):\n    need = target - val\n    if need in seen:\n        ans = (seen[need], i)\n        break\n    seen[val] = i\nprint(ans[0], ans[1])\n",
        "cpp_ref": "#include <iostream>\n#include <unordered_map>\nusing namespace std;\nint main(){ int n; long long t,x; cin>>n>>t; unordered_map<long long,int>mp; for(int i=0;i<n;i++){ cin>>x; if(mp.count(t-x)){ cout<<mp[t-x]<<' '<<i<<'\\n'; return 0; } mp[x]=i; } cout<<\"-1 -1\\n\"; }\n",
        "java_ref": "import java.util.*;\npublic class Main{ public static void main(String[] args){ Scanner sc=new Scanner(System.in); int n=sc.nextInt(); long t=sc.nextLong(); Map<Long,Integer> mp=new HashMap<>(); for(int i=0;i<n;i++){ long x=sc.nextLong(); if(mp.containsKey(t-x)){ System.out.println(mp.get(t-x)+\" \"+i); return; } mp.put(x,i); } System.out.println(\"-1 -1\"); }}\n",
    },
    {
        "title": "Count Primes Below N",
        "slug": "count-primes-below-n",
        "difficulty": ProblemDifficulty.MEDIUM,
        "description": "Given an integer n, count how many prime numbers are strictly less than n.",
        "constraints": "0 <= n <= 10^6",
        "input_format": "A single integer n.",
        "output_format": "Count of primes < n.",
        "examples": [{"input": "10", "output": "4", "explanation": "2, 3, 5, 7."}],
        "cases": [
            ("10", "4", False),
            ("2", "0", False),
            ("0", "0", True),
            ("1", "0", True),
            ("3", "1", True),
            ("20", "8", True),
            ("100", "25", True),
            ("1000", "168", True),
            ("5", "2", True),
            ("30", "10", True),
        ],
        "python_ref": "n = int(input())\nif n <= 2:\n    print(0)\nelse:\n    sieve = [True] * n\n    sieve[0] = sieve[1] = False\n    p = 2\n    while p * p < n:\n        if sieve[p]:\n            sieve[p * p : n : p] = [False] * len(range(p * p, n, p))\n        p += 1\n    print(sum(sieve))\n",
        "cpp_ref": "#include <iostream>\n#include <vector>\nusing namespace std;\nint main(){ int n; cin>>n; if(n<=2){cout<<0<<'\\n';return 0;} vector<bool>p(n,true); p[0]=p[1]=false; for(int i=2;i*i<n;i++)if(p[i])for(int j=i*i;j<n;j+=i)p[j]=false; int c=0; for(bool b:p)if(b)c++; cout<<c<<'\\n'; }\n",
        "java_ref": "import java.util.*;\npublic class Main{ public static void main(String[] args){ Scanner sc=new Scanner(System.in); int n=sc.nextInt(); if(n<=2){System.out.println(0);return;} boolean[] p=new boolean[n]; Arrays.fill(p,true); p[0]=p[1]=false; for(int i=2;i*i<n;i++)if(p[i])for(int j=i*i;j<n;j+=i)p[j]=false; int c=0; for(boolean b:p)if(b)c++; System.out.println(c); }}\n",
    },
    {
        "title": "Longest Increasing Subsequence Length",
        "slug": "longest-increasing-subsequence-length",
        "difficulty": ProblemDifficulty.HARD,
        "description": "Given an array of n integers, compute the length of the strictly longest increasing subsequence.",
        "constraints": "1 <= n <= 10^5",
        "input_format": "Line 1: n. Line 2: n integers.",
        "output_format": "Length of the LIS.",
        "examples": [{"input": "6\n10 9 2 5 3 7", "output": "3", "explanation": "2, 3, 7 has length 3."}],
        "cases": [
            ("6\n10 9 2 5 3 7", "3", False),
            ("5\n5 4 3 2 1", "1", False),
            ("1\n100", "1", True),
            ("5\n1 2 3 4 5", "5", True),
            ("6\n0 1 0 3 2 3", "4", True),
            ("7\n7 7 7 7 7 7 7", "1", True),
            ("8\n10 9 2 5 3 7 101 18", "4", True),
            ("4\n-5 -2 -3 0", "3", True),
            ("5\n4 10 4 3 8", "2", True),
            ("6\n1 3 6 7 9 4", "5", True),
        ],
        "python_ref": "import bisect\nn = int(input())\narr = list(map(int, input().split()))\ntails = []\nfor x in arr:\n    idx = bisect.bisect_left(tails, x)\n    if idx == len(tails):\n        tails.append(x)\n    else:\n        tails[idx] = x\nprint(len(tails))\n",
        "cpp_ref": "#include <iostream>\n#include <vector>\n#include <algorithm>\nusing namespace std;\nint main(){ int n; cin>>n; vector<long long>tails; for(int i=0;i<n;i++){ long long x; cin>>x; auto it=lower_bound(tails.begin(),tails.end(),x); if(it==tails.end())tails.push_back(x); else *it=x; } cout<<tails.size()<<'\\n'; }\n",
        "java_ref": "import java.util.*;\npublic class Main{ public static void main(String[] args){ Scanner sc=new Scanner(System.in); int n=sc.nextInt(); long[] t=new long[n]; int sz=0; for(int i=0;i<n;i++){ long x=sc.nextLong(); int l=0,r=sz; while(l<r){int m=(l+r)/2; if(t[m]<x)l=m+1; else r=m;} t[l]=x; if(l==sz)sz++; } System.out.println(sz); }}\n",
    },
]


def _get_or_create_user(
    db: Session,
    *,
    full_name: str,
    email: str,
    password_hash_value: str,
    role: UserRole,
) -> tuple[User, bool]:
    normalized = email.strip().lower()
    existing = db.query(User).filter(func.lower(User.email) == normalized).first()
    if existing:
        return existing, False

    # Upgrade legacy .local seeded accounts to valid EmailStr-compatible .example.com
    legacy_email = normalized.replace("@codejudge.example.com", "@codejudge.local")
    if legacy_email != normalized:
        legacy = db.query(User).filter(func.lower(User.email) == legacy_email).first()
        if legacy:
            legacy.email = normalized
            db.flush()
            return legacy, False

    user = User(
        full_name=full_name,
        email=normalized,
        hashed_password=password_hash_value,
        role=role,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    return user, True


def seed_database(db: Session) -> dict[str, int]:
    """Idempotently seed baseline users, problems, test cases, and sample submissions."""
    seed_password = os.getenv("SEED_DEFAULT_PASSWORD", "CodeJudgeDev123!")
    hashed_pw = hash_password(seed_password)

    created_users = 0
    created_problems = 0
    created_test_cases = 0
    created_submissions = 0

    admin, c = _get_or_create_user(
        db,
        full_name="Platform Admin",
        email="admin@codejudge.example.com",
        password_hash_value=hashed_pw,
        role=UserRole.ADMIN,
    )
    created_users += int(c)

    teachers: list[User] = []
    for idx in range(1, 3):
        teacher, c = _get_or_create_user(
            db,
            full_name=f"Judge Teacher {idx}",
            email=f"teacher{idx}@codejudge.example.com",
            password_hash_value=hashed_pw,
            role=UserRole.TEACHER,
        )
        teachers.append(teacher)
        created_users += int(c)

    students: list[User] = []
    for idx in range(1, 11):
        student, c = _get_or_create_user(
            db,
            full_name=f"Student User {idx}",
            email=f"student{idx}@codejudge.example.com",
            password_hash_value=hashed_pw,
            role=UserRole.STUDENT,
        )
        students.append(student)
        created_users += int(c)

    seeded_problems: list[Problem] = []
    for idx, p_data in enumerate(_PROBLEMS_DATA):
        problem = db.query(Problem).filter(Problem.slug == p_data["slug"]).first()
        if not problem:
            author = teachers[idx % len(teachers)]
            problem = Problem(
                title=p_data["title"],
                slug=p_data["slug"],
                description=p_data["description"],
                difficulty=p_data["difficulty"],
                constraints=p_data["constraints"],
                input_format=p_data["input_format"],
                output_format=p_data["output_format"],
                examples=p_data["examples"],
                time_limit_ms=2000,
                memory_limit_kb=262144,
                output_limit_kb=1024,
                max_score=100,
                scoring_mode=ScoringMode.PARTIAL,
                execution_weight=0.8,
                ai_weight=0.2,
                auto_release_results=True,
                supported_languages=["python", "cpp", "java", "javascript"],
                starter_code={
                    "python": "# Write your Python 3 solution here\n",
                    "cpp": "#include <iostream>\nusing namespace std;\nint main() { return 0; }\n",
                    "java": "public class Main { public static void main(String[] args) {} }\n",
                    "javascript": 'const fs = require("fs");\nconst input = fs.readFileSync(0, "utf8").trim();\n',
                },
                reference_solutions={
                    "python": p_data["python_ref"],
                    "cpp": p_data["cpp_ref"],
                    "java": p_data["java_ref"],
                },
                is_published=True,
                created_by=author.id,
            )
            db.add(problem)
            db.flush()
            created_problems += 1

        seeded_problems.append(problem)

        existing_case_count = (
            db.query(TestCase).filter(TestCase.problem_id == problem.id).count()
        )
        if existing_case_count == 0:
            for order_idx, (inp, out, hidden) in enumerate(p_data["cases"]):
                db.add(
                    TestCase(
                        problem_id=problem.id,
                        input_data=inp,
                        expected_output=out,
                        is_hidden=hidden,
                        points=10,
                        order_index=order_idx,
                        source=TestCaseSource.MANUAL,
                        approval_status=TestCaseApprovalStatus.APPROVED,
                        reviewed_by=problem.created_by,
                    )
                )
                created_test_cases += 1
            db.flush()

    # Seed sample submissions only if none exist yet for the seeded students/problems.
    for idx in range(min(5, len(students))):
        student = students[idx]
        problem = seeded_problems[idx]
        existing_sub = (
            db.query(Submission)
            .filter(
                Submission.user_id == student.id,
                Submission.problem_id == problem.id,
            )
            .first()
        )
        if existing_sub:
            continue

        is_ac = idx % 2 == 0
        cases = (
            db.query(TestCase)
            .filter(TestCase.problem_id == problem.id)
            .order_by(TestCase.order_index)
            .all()
        )
        sub = Submission(
            user_id=student.id,
            problem_id=problem.id,
            language=ProgrammingLanguage.PYTHON,
            source_code=_PROBLEMS_DATA[idx]["python_ref"]
            if is_ac
            else "print('wrong')\n",
            status=SubmissionStatus.COMPLETED,
            verdict=SubmissionVerdict.AC if is_ac else SubmissionVerdict.WA,
            score=100.0 if is_ac else 0.0,
            execution_score=100.0 if is_ac else 0.0,
            ai_score=92.0 if is_ac else 35.0,
            max_score=100.0,
            passed_test_cases=len(cases) if is_ac else 0,
            total_test_cases=len(cases),
            execution_time_ms=35 if is_ac else 22,
            memory_used_kb=9200,
            is_released=True,
        )
        db.add(sub)
        db.flush()

        for tc in cases:
            db.add(
                SubmissionTestResult(
                    submission_id=sub.id,
                    test_case_id=tc.id,
                    passed=is_ac,
                    verdict=SubmissionVerdict.AC if is_ac else SubmissionVerdict.WA,
                    execution_time_ms=10,
                    memory_used_kb=9200,
                    actual_output=tc.expected_output if is_ac else "wrong",
                )
            )

        db.add(
            AIEvaluation(
                submission_id=sub.id,
                model_name="static-heuristic-v1",
                provider_name="heuristic_fallback",
                prompt_version="v1",
                status=AIEvaluationStatus.COMPLETED,
                overall_score=92.0 if is_ac else 35.0,
                rubric_scores={
                    "correctness": 100.0 if is_ac else 0.0,
                    "efficiency": 90.0 if is_ac else 40.0,
                    "readability": 85.0 if is_ac else 60.0,
                },
                feedback_summary="Sample seeded evaluation.",
                strengths=["Clean solution structure."] if is_ac else [],
                improvements=[] if is_ac else ["Read input dynamically and verify logic."],
                suspicious_patterns=[] if is_ac else ["Hardcoded print statement."],
                is_hardcoded_suspected=not is_ac,
            )
        )
        created_submissions += 1

    db.commit()
    return {
        "created_users": created_users,
        "created_problems": created_problems,
        "created_test_cases": created_test_cases,
        "created_submissions": created_submissions,
        "admin_id": admin.id,
    }


def main() -> None:
    if settings.ENVIRONMENT == "production" and os.getenv("ALLOW_PROD_SEED") != "1":
        raise RuntimeError("Refusing to seed production without ALLOW_PROD_SEED=1")
    with SessionLocal() as db:
        summary = seed_database(db)
        print("Seed completed:", summary)


if __name__ == "__main__":
    main()
