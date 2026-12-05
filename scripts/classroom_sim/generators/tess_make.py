"""Hand-written attempts by the instructor (student "tess"): one known bug each, its minimal fix, some correct work."""
import json
from pathlib import Path

H = "#include <bits/stdc++.h>\nusing namespace std;\n"
A = []


def add(problem, label, note, code, fixed=None):
    A.append({"problem": problem, "label": label, "note": note, "code": code, "fixed_code": fixed})


# CP09 sum of squares: n up to 100000 makes the sum about 3.3e14
bug = H + "int main(){\n    int n; cin >> n;\n    int s = 0;\n    for (int i = 0; i < n; i++) s += i * i;\n    cout << s << endl;\n}\n"
add("CP09", "CPP_INT_OVERFLOW", "the running sum is an int and outgrows it for large n", bug,
    bug.replace("int s = 0;", "long long s = 0;").replace("s += i * i;", "s += 1LL * i * i;"))
add("CP09", "CORRECT", "passes", bug.replace("int s = 0;", "long long s = 0;").replace("s += i * i;", "s += 1LL * i * i;"))

# CP16 median without sorting
bug = H + "int main(){\n    int n; cin >> n;\n    vector<long long> a(n);\n    for (auto &x : a) cin >> x;\n    cout << a[n / 2] << \"\\n\";\n    return 0;\n}\n"
add("CP16", "OTHER_ERROR", "prints the middle element without sorting first", bug,
    bug.replace("    cout << a[n / 2]", "    sort(a.begin(), a.end());\n    cout << a[n / 2]"))

# CP14 k-th smallest, 1-based k used as a 0-based index
bug = H + "int main(){\n    int n; cin >> n;\n    vector<int> v(n);\n    for (int i = 0; i < n; i++) cin >> v[i];\n    int k; cin >> k;\n    sort(v.begin(), v.end());\n    cout << v[k] << endl;\n}\n"
add("CP14", "CPP_OFF_BY_ONE", "uses k as a 0-based index although k counts from 1", bug, bug.replace("v[k]", "v[k - 1]"))

# CP21 shift right: reads the element at index n
bug = H + "int main(){\n    int n; cin >> n;\n    vector<long long> v(n);\n    for (int i = 0; i < n; i++) cin >> v[i];\n    long long last = v[n];\n    for (int i = n - 1; i > 0; i--) v[i] = v[i - 1];\n    v[0] = last;\n    for (int i = 0; i < n; i++) cout << v[i] << (i + 1 < n ? ' ' : '\\n');\n}\n"
add("CP21", "CPP_ARRAY_BOUNDS", "reads the last value from index size() instead of size()-1", bug, bug.replace("v[n];", "v[n - 1];"))

# CP22 sum of last k values: loop runs to <= n
bug = H + "int main(){\n    int n; cin >> n;\n    vector<long long> v(n);\n    for (auto &x : v) cin >> x;\n    int k; cin >> k;\n    long long sum = 0;\n    for (int i = n - k; i <= n; i++) sum += v[i];\n    cout << sum << endl;\n}\n"
add("CP22", "CPP_LOOP_BOUNDARY", "the loop test uses <= n so it also adds v[n]", bug, bug.replace("i <= n;", "i < n;"))

# CP25 grade: 90 falls into B
bug = H + "int main(){\n    int score; cin >> score;\n    if (score < 0 || score > 100) cout << \"INVALID\";\n    else if (score > 90 && score <= 100) cout << \"A\";\n    else if (score >= 80 && score <= 89) cout << \"B\";\n    else if (score >= 70 && score <= 79) cout << \"C\";\n    else if (score >= 60 && score <= 69) cout << \"D\";\n    else cout << \"F\";\n    cout << endl;\n}\n"
add("CP25", "CPP_RANGE_CHECK", "the A band uses > 90 so a score of exactly 90 is not an A", bug, bug.replace("score > 90 &&", "score >= 90 &&"))

# CP27 water: 0 should be SOLID
bug = H + "int main(){\n    int t; cin >> t;\n    if (t < 0) cout << \"SOLID\\n\";\n    else if (t >= 1 && t <= 99) cout << \"LIQUID\\n\";\n    else cout << \"GAS\\n\";\n}\n"
add("CP27", "CPP_RANGE_CHECK", "uses t < 0 for SOLID so 0 degrees is reported as GAS", bug, bug.replace("if (t < 0)", "if (t <= 0)"))

# CP28 cinema: chained comparisons
bug = H + "int main(){\n    int age; cin >> age;\n    if (age < 0) cout << -1;\n    else if (0 <= age <= 5) cout << 0;\n    else if (6 <= age <= 17) cout << 7;\n    else if (18 <= age <= 64) cout << 12;\n    else cout << 8;\n    cout << \"\\n\";\n}\n"
fixed = bug.replace("0 <= age <= 5", "0 <= age && age <= 5").replace("6 <= age <= 17", "6 <= age && age <= 17").replace("18 <= age <= 64", "18 <= age && age <= 64")
add("CP28", "CPP_RANGE_CHECK", "chained comparisons like 0 <= age <= 5 are always true", bug, fixed)
add("CP28", "CORRECT", "passes", fixed)

# CP29 sign: assignment in the condition
bug = H + "int main(){\n    long long x; cin >> x;\n    if (x = 0) cout << \"ZERO\";\n    else if (x > 0) cout << \"POSITIVE\";\n    else cout << \"NEGATIVE\";\n    cout << endl;\n}\n"
add("CP29", "CPP_ASSIGN_VS_COMPARE", "writes x = 0 in the condition, which sets x to zero", bug, bug.replace("if (x = 0)", "if (x == 0)"))

# CP30 password: cin >> stops at a space
bug = H + "int main(){\n    string s;\n    cin >> s;\n    if (s.size() >= 8) cout << \"OK\" << endl;\n    else cout << \"TOO SHORT\" << endl;\n}\n"
add("CP30", "OTHER_ERROR", "reads with cin >> so a line with spaces is cut at the first space", bug, bug.replace("    cin >> s;", "    getline(cin, s);"))

# CP33 sum_to: recursive call does not approach the base case
bug = H + "long long sum_to(int n){\n    if (n <= 0) return 0;\n    return n + sum_to(n);\n}\nint main(){\n    int n; cin >> n;\n    cout << sum_to(n) << endl;\n}\n"
add("CP33", "CPP_MISSING_BASE_CASE", "recurses on n instead of n - 1, so it never reaches the base case", bug, bug.replace("sum_to(n);\n}", "sum_to(n - 1);\n}"))

# CP35 fib: no base case for 0
bug = H + "long long fib(int n){\n    if (n == 1) return 1;\n    return fib(n - 1) + fib(n - 2);\n}\nint main(){\n    int n; cin >> n;\n    cout << fib(n) << endl;\n}\n"
add("CP35", "CPP_MISSING_BASE_CASE", "only n == 1 stops the recursion, so fib(0) and fib(n-2) run forever", bug,
    bug.replace("    if (n == 1) return 1;", "    if (n <= 0) return 0;\n    if (n == 1) return 1;"))

# CP36 halving steps: n never changes
bug = H + "int main(){\n    long long n; cin >> n;\n    int steps = 0;\n    while (n > 0) {\n        steps++;\n    }\n    cout << steps << endl;\n}\n"
fixed = bug.replace("        steps++;\n", "        steps++;\n        n /= 2;\n")
add("CP36", "CPP_STALE_EXIT", "the loop tests n but never halves it", bug, fixed)
add("CP36", "CORRECT", "passes", fixed)

# CP38 sentinel: reads only once
bug = H + "int main(){\n    int x; cin >> x;\n    int cnt = 0, sum = 0;\n    while (x != -1) {\n        cnt++;\n        sum += x;\n    }\n    cout << cnt << \" \" << sum << endl;\n}\n"
add("CP38", "CPP_STALE_EXIT", "x is read once before the loop and never again, so the loop never ends", bug,
    bug.replace("        sum += x;\n", "        sum += x;\n        cin >> x;\n"))

# CP37 last position: scans forward and stops at the first match
bug = H + "int main(){\n    int n; cin >> n;\n    vector<long long> v(n);\n    for (auto &x : v) cin >> x;\n    long long t; cin >> t;\n    int pos = -1;\n    for (int i = 0; i < n; i++) {\n        if (v[i] == t) { pos = i; break; }\n    }\n    if (pos < 0) cout << \"NOT FOUND\\n\"; else cout << pos << \"\\n\";\n}\n"
add("CP37", "CPP_WRONG_LOOP_DIR", "scans from the start and stops at the first match, so it reports the first position", bug,
    bug.replace("for (int i = 0; i < n; i++) {", "for (int i = n - 1; i >= 0; i--) {"))

# CP11 reverse order printed ascending
bug = H + "int main(){\n    int n; cin >> n;\n    for (int i = 0; i < n; i++) cout << i << \"\\n\";\n}\n"
add("CP11", "CPP_WRONG_LOOP_DIR", "prints 0 to n-1 ascending instead of n-1 down to 0", bug,
    bug.replace("for (int i = 0; i < n; i++)", "for (int i = n - 1; i >= 0; i--)"))

# CP02 largest value: prints its position
bug = H + "int main(){\n    int n; cin >> n;\n    if (n == 0) { cout << \"NONE\\n\"; return 0; }\n    vector<int> a(n);\n    for (int i = 0; i < n; i++) cin >> a[i];\n    int best = 0;\n    for (int i = 1; i < n; i++) if (a[i] > a[best]) best = i;\n    cout << best << \"\\n\";\n}\n"
add("CP02", "M02_INDEX_VALUE", "prints the position of the largest value instead of the value", bug, bug.replace("cout << best <<", "cout << a[best] <<"))

# CP17 absolute value: prints inside the function
bug = H + "int absolute_value(int x){\n    if (x < 0) cout << -x << endl;\n    else cout << x << endl;\n    return 0;\n}\nint main(){\n    int x; cin >> x;\n    cout << absolute_value(x) << endl;\n}\n"
add("CP17", "M03_MISSING_RETURN", "the function prints the answer and returns 0, so main prints an extra 0", bug,
    H + "int absolute_value(int x){\n    if (x < 0) return -x;\n    return x;\n}\nint main(){\n    int x; cin >> x;\n    cout << absolute_value(x) << endl;\n}\n")

# CP18 correct but unusual
add("CP18", "CORRECT", "passes", H + "int largest_of_three(int a, int b, int c){ return max({a, b, c}); }\nint main(){\n    long long a, b, c; cin >> a >> b >> c;\n    cout << (long long)largest_of_three((int)a, (int)b, (int)c) + 1 << '\\n';\n}\n")

# CP40 sum before the index outgrows int
bug = H + "int main(){\n    int n; cin >> n;\n    vector<long long> v(n);\n    for (auto &x : v) cin >> x;\n    long long t; cin >> t;\n    int i = 0;\n    int sum = 0;\n    while (i < n && v[i] < t) { sum += v[i]; i++; }\n    cout << i << \" \" << sum << endl;\n}\n"
add("CP40", "CPP_INT_OVERFLOW", "the sum of up to 100000 values near 1e9 is kept in an int", bug, bug.replace("int sum = 0;", "long long sum = 0;"))

# CP10 count multiples: starts at 1 and misses 0
bug = H + "int main(){\n    int n, k; cin >> n >> k;\n    int count = 0;\n    for (int i = 1; i < n; i++) if (i % k == 0) count++;\n    cout << count << endl;\n}\n"
add("CP10", "CPP_OFF_BY_ONE", "starts counting at 1, so 0 (a multiple of every k) is missed", bug, bug.replace("int i = 1;", "int i = 0;"))

# CP06 prompt text
bug = H + "int main(){\n    int x;\n    cout << \"Enter x: \";\n    cin >> x;\n    if (x == 0) cout << \"ZERO\" << endl;\n    else cout << \"NONZERO\" << endl;\n}\n"
add("CP06", "OTHER_ERROR", "prints an input prompt, which is not part of the expected output", bug, bug.replace("    cout << \"Enter x: \";\n", ""))

# CP23 value before the last: uses n-1
bug = H + "int main(){\n    int n; cin >> n;\n    vector<long long> v(n);\n    for (auto &x : v) cin >> x;\n    cout << v[n - 1] << endl;\n}\n"
add("CP23", "CPP_OFF_BY_ONE", "prints index n-1 (the last value) instead of n-2", bug, bug.replace("v[n - 1]", "v[n - 2]"))

# CP01 correct
add("CP01", "CORRECT", "passes", H + "int main(){ long long n; cin >> n; cout << (n > 0 ? n * (n - 1) / 2 : 0) << endl; }\n")

seen = {}
out = []
for i, a in enumerate(A, 1):
    seen[a["problem"]] = seen.get(a["problem"], 0) + 1
    out.append({"seq": i, "problem": a["problem"], "attempt": seen[a["problem"]], "label": a["label"], "note": a["note"],
                "code": a["code"], "fixed_code": a["fixed_code"]})
Path(__file__).with_name("student_tess.json").write_text(json.dumps({"student": "tess", "attempts": out}, indent=1), encoding="utf8")
print(len(out), "attempts")
