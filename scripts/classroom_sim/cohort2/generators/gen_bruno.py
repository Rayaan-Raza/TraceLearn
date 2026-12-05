import json, sys

A = []


def add(problem, attempt, label, note, code, fixed):
    A.append({"seq": len(A) + 1, "problem": problem, "attempt": attempt, "label": label,
              "note": note, "code": code.lstrip("\n"), "fixed_code": fixed.lstrip("\n") if fixed else None})


# 1 CP01 LOOP_BOUNDARY
c = r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    int i = 0, s = 0;
    while (i <= n) {
        s += i;
        i++;
    }
    cout << s << endl;
}
'''
add("CP01", 1, "CPP_LOOP_BOUNDARY", "my loop added n itself, 5 gave 15 instead of 10",
    c, c.replace("while (i <= n)", "while (i < n)"))

# 2 CP01 CORRECT
add("CP01", 2, "CORRECT", "passes", r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    int i = 0, s = 0;
    while (i < n) s += i++;
    cout << s << endl;
}
''', None)

# 3 CP02 OTHER_ERROR (max starts at 0)
c = r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    if (n == 0) { cout << "NONE\n"; return 0; }
    int mx = 0, x;
    for (int i = 0; i < n; i++) {
        cin >> x;
        if (x > mx) mx = x;
    }
    cout << mx << "\n";
}
'''
add("CP02", 1, "OTHER_ERROR", "started max at 0 so all-negative input printed 0",
    c, c.replace("int mx = 0, x;\n    for (int i = 0; i < n; i++) {\n        cin >> x;",
                 "int mx, x;\n    cin >> mx;\n    for (int i = 1; i < n; i++) {\n        cin >> x;"))

# 4 CP02 CORRECT
add("CP02", 2, "CORRECT", "passes", r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    if (!n) { cout << "NONE\n"; return 0; }
    int mx, x;
    cin >> mx;
    for (int i = 1; i < n; i++) {
        cin >> x;
        mx = max(mx, x);
    }
    cout << mx << "\n";
}
''', None)

# 5 CP07 MISSING_BASE_CASE
c = r'''
#include <iostream>
using namespace std;

long long factorial(int n) {
    if (n == 1) return 1;
    return n * factorial(n - 1);
}

int main() {
    int n;
    cin >> n;
    cout << factorial(n) << endl;
    return 0;
}
'''
add("CP07", 1, "CPP_MISSING_BASE_CASE", "stopped only at n == 1, so n = 0 kept going down and crashed",
    c, c.replace("if (n == 1) return 1;", "if (n <= 1) return 1;"))

# 6 CP08 M02_INDEX_VALUE
c = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n, t;
    cin >> n;
    vector<int> v(n);
    for (auto &x : v) cin >> x;
    cin >> t;
    int i = 0;
    while (i < n && v[i] != t) i++;
    if (i == n) cout << "NOT FOUND\n";
    else cout << v[i] << "\n";
}
'''
add("CP08", 1, "M02_INDEX_VALUE", "printed the number I found, not where it was",
    c, c.replace("else cout << v[i] <<", "else cout << i <<"))

# 7 CP08 CORRECT
add("CP08", 2, "CORRECT", "passes", r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n, t;
    cin >> n;
    vector<int> v(n);
    for (auto &x : v) cin >> x;
    cin >> t;
    int i = 0;
    while (i < n && v[i] != t) i++;
    if (i == n) cout << "NOT FOUND\n";
    else cout << i << "\n";
}
''', None)

# 8 CP11 WRONG_LOOP_DIR
c = r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    // print the range
    for (int i = 0; i < n; i++)
        cout << i << "\n";
}
'''
add("CP11", 1, "CPP_WRONG_LOOP_DIR", "printed 0 1 2 going up, it wanted 2 1 0",
    c, c.replace("for (int i = 0; i < n; i++)", "for (int i = n - 1; i >= 0; i--)"))

# 9 CP13 ARRAY_BOUNDS
c = r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    int a[1000];
    for (int i = 0; i < n; i++) cin >> a[i];
    if (n == 0) { cout << "NONE\n"; return 0; }
    sort(a, a + n);
    int i = n - 1;
    while (i > 0 && a[i - 1] == a[n - 1]) i--;
    if (i == 0) cout << "NONE\n";
    else cout << a[i - 1] << "\n";
}
'''
add("CP13", 1, "CPP_ARRAY_BOUNDS", "kept the array size 1000 from the earlier problems but n goes up to 100000",
    c, c.replace("int a[1000];", "int a[100000];"))

# 10 CP14 OTHER_ERROR (no sort)
c = r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n, k;
    cin >> n;
    vector<int> v(n);
    for (int i = 0; i < n; i++) cin >> v[i];
    cin >> k;
    cout << v[k - 1] << endl;
}
'''
add("CP14", 1, "OTHER_ERROR", "went straight to v[k-1] and never sorted the list",
    c, c.replace("    cin >> k;\n", "    cin >> k;\n    sort(v.begin(), v.end());\n"))

# 11 CP16 ARRAY_BOUNDS
c = r'''
#include <iostream>
#include <algorithm>
using namespace std;

int main() {
    int n;
    cin >> n;
    int v[1001];
    for (int i = 0; i < n; i++)
        cin >> v[i];
    sort(v, v + n);
    cout << v[n / 2] << endl;
    return 0;
}
'''
add("CP16", 1, "CPP_ARRAY_BOUNDS", "array of 1001 is way too small, n can be 100000",
    c, c.replace("int v[1001];", "int v[100001];"))

# 12 CP17 OTHER_ERROR (sign flipped)
c = r'''
#include <iostream>
using namespace std;

int absolute_value(int x) {
    return x < 0 ? x : -x;
}

int main() {
    int x;
    cin >> x;
    cout << absolute_value(x) << endl;
}
'''
add("CP17", 1, "OTHER_ERROR", "got the two sides of the ?: swapped so it made everything negative",
    c, c.replace("return x < 0 ? x : -x;", "return x < 0 ? -x : x;"))

# 13 CP20 OTHER_ERROR (returns b)
c = r'''
#include <iostream>
using namespace std;

int gcd(int a, int b) {
    while (b != 0) {
        int r = a % b;
        a = b;
        b = r;
    }
    return b;
}

int main() {
    int a, b;
    cin >> a >> b;
    cout << gcd(a, b) + 1 << endl;
}
'''
add("CP20", 1, "OTHER_ERROR", "returned b after the loop, but b is always 0 there, the answer is in a",
    c, c.replace("    return b;\n}", "    return a;\n}"))

# 14 CP21 WRONG_LOOP_DIR
c = r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (int &x : v) cin >> x;
    int last = v[n - 1];
    for (int i = 1; i < n; i++)
        v[i] = v[i - 1];
    v[0] = last;
    for (int i = 0; i < n; i++)
        cout << v[i] << (i + 1 < n ? " " : "\n");
}
'''
add("CP21", 1, "CPP_WRONG_LOOP_DIR", "shifted from the front so v[0] got copied all the way along (4 1 1 1)",
    c, c.replace("for (int i = 1; i < n; i++)\n        v[i] = v[i - 1];",
                 "for (int i = n - 1; i >= 1; i--)\n        v[i] = v[i - 1];"))

# 15 CP21 CORRECT
add("CP21", 2, "CORRECT", "passes", r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (int &x : v) cin >> x;
    int last = v[n - 1];
    for (int i = n - 1; i > 0; i--) v[i] = v[i - 1];
    v[0] = last;
    for (int i = 0; i < n; i++) {
        if (i) cout << ' ';
        cout << v[i];
    }
    cout << '\n';
}
''', None)

# 16 CP23 OFF_BY_ONE
c = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (int i = 0; i < n; i++) cin >> v[i];
    cout << v[n - 1] << "\n";
}
'''
add("CP23", 1, "CPP_OFF_BY_ONE", "used n-1 and got the last one, needed n-2 for the one before it",
    c, c.replace("cout << v[n - 1]", "cout << v[n - 2]"))

# 17 CP31 OTHER_ERROR (|| for &&)
c = r'''
#include <iostream>
using namespace std;

int main() {
    int x, p, q;
    cin >> x >> p >> q;
    if (x % p == 0 || x % q == 0) cout << "YES\n";
    else cout << "NO\n";
}
'''
add("CP31", 1, "OTHER_ERROR", "typed || so one divisor was enough, it needs both",
    c, c.replace("x % p == 0 || x % q == 0", "x % p == 0 && x % q == 0"))

# 18 CP33 MISSING_BASE_CASE
c = r'''
#include <iostream>
using namespace std;

long long sum_to(int n) {
    if (n <= 0) return 0;
    return n + sum_to(n);
}

int main() {
    int n;
    cin >> n;
    cout << sum_to(n) << endl;
}
'''
add("CP33", 1, "CPP_MISSING_BASE_CASE", "called sum_to(n) again instead of sum_to(n - 1), it never gets to 0",
    c, c.replace("return n + sum_to(n);", "return n + sum_to(n - 1);"))

# 19 CP36 STALE_EXIT
c = r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    int m = n, steps = 0;
    while (n > 0) {
        m /= 2;
        steps++;
    }
    cout << steps << endl;
}
'''
add("CP36", 1, "CPP_STALE_EXIT", "halved m but the while checks n, so it runs forever for n > 0",
    c, c.replace("while (n > 0)", "while (m > 0)"))

# 20 CP37 M02_INDEX_VALUE
c = r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<long long> a(n);
    for (auto &x : a) cin >> x;
    long long t;
    cin >> t;
    int pos = -1;
    for (int i = n - 1; i >= 0; i--) {
        if (a[i] == t) { pos = i; break; }
    }
    if (pos < 0) cout << "NOT FOUND" << endl;
    else cout << a[pos] << endl;
}
'''
add("CP37", 1, "M02_INDEX_VALUE", "printed a[pos], that is just t again, should print pos",
    c, c.replace("else cout << a[pos] << endl;", "else cout << pos << endl;"))

# 21 CP38 STALE_EXIT
c = r'''
#include <iostream>
using namespace std;

int main() {
    int x, cnt = 0, sum = 0;
    cin >> x;
    while (x != -1) {
        cnt++;
        sum += x;
    }
    cout << cnt << " " << sum << endl;
}
'''
add("CP38", 1, "CPP_STALE_EXIT", "read x once before the loop and never read the next one inside, it hangs",
    c, c.replace("        sum += x;\n    }", "        sum += x;\n        cin >> x;\n    }"))

# 22 CP38 CORRECT
add("CP38", 2, "CORRECT", "passes", r'''
#include <iostream>
using namespace std;

int main() {
    int x, cnt = 0, sum = 0;
    while (cin >> x && x != -1) {
        cnt++;
        sum += x;
    }
    cout << cnt << " " << sum << endl;
}
''', None)

# 23 CP39 STALE_EXIT
c = r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> a(n);
    for (int i = 0; i < n; i++) cin >> a[i];
    int i = 0, pos = -1;
    while (i < n) {
        if (a[i] < 0) { pos = i; break; }
    }
    if (pos == -1) cout << "NONE\n";
    else cout << pos << "\n";
}
'''
add("CP39", 1, "CPP_STALE_EXIT", "forgot i++ in the while again, stuck on a[0] when it is not negative",
    c, c.replace("        if (a[i] < 0) { pos = i; break; }\n    }",
                 "        if (a[i] < 0) { pos = i; break; }\n        i++;\n    }"))

# 24 CP39 CORRECT
add("CP39", 2, "CORRECT", "passes", r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> a(n);
    for (int i = 0; i < n; i++) cin >> a[i];
    int i = 0;
    while (i < n && a[i] >= 0) i++;
    if (i == n) cout << "NONE\n";
    else cout << i << "\n";
}
''', None)

# 25 CP40 CORRECT
add("CP40", 1, "CORRECT", "passes", r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<long long> v(n);
    for (auto &x : v) cin >> x;
    long long t;
    cin >> t;
    int i = 0;
    long long s = 0;
    while (i < n) {
        if (v[i] >= t) break;
        s += v[i];
        i++;
    }
    cout << i << " " << s << endl;
}
''', None)

for a in A:
    if a["fixed_code"] is not None and a["fixed_code"] == a["code"]:
        sys.exit("replace failed at seq %d" % a["seq"])

json.dump({"student": "bruno", "attempts": A}, open(sys.argv[1], "w", encoding="utf8"), indent=1)
print(len(A))
