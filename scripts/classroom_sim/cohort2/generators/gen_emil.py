import json, sys

A = []


def add(problem, label, note, code, fixed=None):
    att = sum(1 for a in A if a["problem"] == problem) + 1
    A.append({"seq": len(A) + 1, "problem": problem, "attempt": att, "label": label,
              "note": note, "code": code.lstrip("\n"), "fixed_code": fixed.lstrip("\n") if fixed else None})


# ---------- CP01 ----------
cp01 = r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    long long ans = 0;
    for (int i = 0; i <= n; i++) {
        ans += i;
    }
    cout << ans << endl;
    return 0;
}
'''
cp01_ok = cp01.replace("i <= n", "i < n")
add("CP01", "CPP_LOOP_BOUNDARY", "went all the way up to n, but n itself is not supposed to be in the range", cp01, cp01_ok)
add("CP01", "CORRECT", "passes", cp01_ok)

# ---------- CP02 ----------
cp02 = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    if (n == 0) {
        cout << "NONE" << endl;
        return 0;
    }
    vector<int> v(n);
    for (int i = 0; i < n; i++) cin >> v[i];

    int best = 0;
    for (int x : v) {
        if (x > best) best = x;
    }
    cout << best << endl;
    return 0;
}
'''
add("CP02", "OTHER_ERROR", "started best at 0, so when every number is negative it just prints 0",
    cp02, cp02.replace("int best = 0;", "int best = v[0];"))

# ---------- CP03 ----------
cp03 = r'''
#include <iostream>
using namespace std;

int twice(int x) {
    cout << x * 2 << endl;
}

int main() {
    int x;
    cin >> x;
    cout << twice(x) + 1 << endl;
    return 0;
}
'''
cp03_ok = cp03.replace("    cout << x * 2 << endl;\n", "    return x * 2;\n")
add("CP03", "M03_MISSING_RETURN", "twice shows the answer on screen but main gets nothing back to add 1 to", cp03, cp03_ok)
add("CP03", "CORRECT", "passes", cp03_ok)

# ---------- CP08 ----------
cp08 = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> nums(n);
    for (int i = 0; i < n; i++) {
        cin >> nums[i];
    }
    int t;
    cin >> t;

    // look for t
    for (int i = 0; i < n; i++) {
        if (nums[i] == t) {
            cout << nums[i] << endl;
            return 0;
        }
    }
    cout << "NOT FOUND" << endl;
    return 0;
}
'''
cp08_ok = cp08.replace("cout << nums[i] << endl;", "cout << i << endl;")
add("CP08", "M02_INDEX_VALUE", "printed the number I found instead of where it is", cp08, cp08_ok)
add("CP08", "CORRECT", "passes", cp08_ok)

# ---------- CP09 ----------
cp09 = r'''
#include <iostream>
using namespace std;

int main() {
    long long n;
    cin >> n;
    long long ans = 0;
    for (long long i = 0; i < n; i++) {
        ans += i;
    }
    cout << ans << endl;
    return 0;
}
'''
add("CP09", "OTHER_ERROR", "copied my CP01 loop and forgot to square each number",
    cp09, cp09.replace("ans += i;", "ans += i * i;"))

# ---------- CP10 ----------
cp10 = r'''
#include <iostream>
using namespace std;

int main() {
    int n, k;
    cin >> n >> k;
    int cnt = 0;
    for (int i = 0; i <= n; i++)
        if (i % k == 0)
            cnt++;
    cout << cnt << "\n";
}
'''
add("CP10", "CPP_LOOP_BOUNDARY", "checked i = n too, but the range stops before n",
    cp10, cp10.replace("i <= n", "i < n"))

# ---------- CP11 ----------
cp11 = r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    // print the range
    for (int i = 0; i < n; i++) {
        cout << i << "\n";
    }
    return 0;
}
'''
add("CP11", "CPP_WRONG_LOOP_DIR", "printed 0 up to n-1, it wanted them from n-1 down to 0",
    cp11, cp11.replace("for (int i = 0; i < n; i++)", "for (int i = n - 1; i >= 0; i--)"))

# ---------- CP13 ----------
cp13 = r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (auto &x : v) cin >> x;

    sort(v.begin(), v.end());
    unique(v.begin(), v.end());

    if (v.size() < 2) cout << "NONE\n";
    else cout << v[v.size() - 2] << "\n";
    return 0;
}
'''
add("CP13", "OTHER_ERROR", "thought unique() throws the duplicates away by itself, the vector still has them at the end",
    cp13, cp13.replace("    unique(v.begin(), v.end());", "    v.erase(unique(v.begin(), v.end()), v.end());"))

# ---------- CP14 ----------
cp14 = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n, k;
    cin >> n;
    vector<int> v(n);
    for (int i = 0; i < n; i++) cin >> v[i];
    cin >> k;
    // k counts from 1
    cout << v[k - 1] << endl;
    return 0;
}
'''
add("CP14", "OTHER_ERROR", "took the k-th number straight from the input, never sorted it",
    cp14, cp14.replace("#include <vector>\n", "#include <vector>\n#include <algorithm>\n")
               .replace("    cin >> k;\n", "    cin >> k;\n    sort(v.begin(), v.end());\n"))

# ---------- CP15 ----------
cp15 = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (int i = 0; i < n; i++) cin >> v[i];
    int t;
    cin >> t;

    int count;
    for (int x : v) {
        if (x == t) count++;
    }
    cout << count << endl;
    return 0;
}
'''
add("CP15", "CPP_UNINITIALIZED_VAR", "never set count to 0 before adding to it",
    cp15, cp15.replace("int count;", "int count = 0;"))

# ---------- CP16 ----------
cp16 = r'''
#include <iostream>
#include <algorithm>
using namespace std;

int main() {
    int a[1000];
    int n;
    cin >> n;
    for (int i = 0; i < n; i++) cin >> a[i];
    sort(a, a + n);
    cout << a[n / 2] << endl;
    return 0;
}
'''
cp16_ok = cp16.replace("    int a[1000];\n", "").replace("using namespace std;\n", "using namespace std;\n\nint a[100000];\n")
add("CP16", "CPP_ARRAY_BOUNDS", "kept the size 1000 array from the max problem, but here n can be 100000",
    cp16, cp16_ok)

# ---------- CP20 ----------
cp20 = r'''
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
    return 0;
}
'''
add("CP20", "OTHER_ERROR", "returned b after the loop but b is always 0 there, the answer sits in a",
    cp20, cp20.replace("    return b;", "    return a;"))

# ---------- CP21 ----------
cp21 = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (int i = 0; i < n; i++) cin >> v[i];

    int last = v[n - 1];
    for (int i = n - 1; i > 0; i--) {
        v[i] = v[i - 1];
    }
    v[0] = last;

    for (int i = 0; i < n; i++) {
        if (i > 0) cout << " ";
        cout << v[i];
    }
    cout << endl;
    return 0;
}
'''
add("CP21", "CORRECT", "passes", cp21)

# ---------- CP22 ----------
cp22 = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n, k;
    cin >> n;
    vector<int> v;
    for (int i = 0; i < n; i++) cin >> v[i];
    cin >> k;

    long long sum = 0;
    for (int i = n - k; i < n; i++) sum += v[i];
    cout << sum << endl;
    return 0;
}
'''
add("CP22", "CPP_ARRAY_BOUNDS", "made the vector but never gave it a size, then read straight into v[i]",
    cp22, cp22.replace("vector<int> v;", "vector<int> v(n);"))

# ---------- CP24 ----------
cp24 = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (int &x : v) cin >> x;
    int i;
    cin >> i;
    if (i >= 0 && i < (int)v.size())
        cout << v[i] << endl;
    else
        cout << "OUT_OF_RANGE" << endl;
    return 0;
}
'''
add("CP24", "CORRECT", "passes", cp24)

# ---------- CP36 ----------
cp36 = r'''
#include <iostream>
using namespace std;

int halvings(int n) {
    int steps;
    while (n > 0) {
        n = n / 2;
        steps++;
    }
    return steps;
}

int main() {
    int n;
    cin >> n;
    cout << halvings(n) << endl;
    return 0;
}
'''
add("CP36", "CPP_UNINITIALIZED_VAR", "steps started at whatever was in memory, I didn't start it at 0",
    cp36, cp36.replace("int steps;", "int steps = 0;"))

# ---------- CP38 ----------
cp38 = r'''
#include <iostream>
using namespace std;

int main() {
    int x;
    int count = 0, sum = 0;
    cin >> x;
    while (x != -1) {
        count++;
        sum += x;
    }
    cout << count << " " << sum << endl;
    return 0;
}
'''
add("CP38", "CPP_STALE_EXIT", "only read x once before the loop, so it keeps adding the same number forever",
    cp38, cp38.replace("        sum += x;\n", "        sum += x;\n        cin >> x;\n"))

# ---------- CP39 ----------
cp39 = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (int i = 0; i < n; i++) cin >> v[i];

    for (int i = 0; i < n; i++) {
        if (v[i] < 0) {
            cout << v[i] << endl;
            return 0;
        }
    }
    cout << "NONE" << endl;
    return 0;
}
'''
add("CP39", "M02_INDEX_VALUE", "printed the negative number itself, not its position",
    cp39, cp39.replace("cout << v[i] << endl;", "cout << i << endl;"))

# ---------- CP40 ----------
cp40 = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<long long> v(n);
    for (int i = 0; i < n; i++) cin >> v[i];
    long long t;
    cin >> t;

    long long sum = 0;
    long long ans = n;
    for (int i = 0; i < n; i++) {
        if (v[i] >= t) {
            ans = v[i];
            break;
        }
        sum += v[i];
    }
    cout << ans << " " << sum << endl;
    return 0;
}
'''
cp40_ok = cp40.replace("ans = v[i];", "ans = i;")
add("CP40", "M02_INDEX_VALUE", "stored the value that reaches t in ans, the answer wants its index",
    cp40, cp40_ok)
add("CP40", "CORRECT", "passes", cp40_ok)

# ---------- CP37 ----------
cp37 = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (int i = 0; i < n; i++) cin >> v[i];
    int t;
    cin >> t;

    for (int i = 0; i < n; i++) {
        if (v[i] == t) {
            cout << i << endl;
            return 0;
        }
    }
    cout << "NOT FOUND" << endl;
    return 0;
}
'''
cp37_ok = cp37.replace("for (int i = 0; i < n; i++) {\n        if (v[i] == t)",
                       "for (int i = n - 1; i >= 0; i--) {\n        if (v[i] == t)")
assert cp37_ok != cp37
add("CP37", "CPP_WRONG_LOOP_DIR", "reused my first-position search going forward, so it stops at the first match not the last",
    cp37, cp37_ok)
add("CP37", "CORRECT", "passes", cp37_ok)

for a in A:
    if a["fixed_code"] is not None:
        assert a["fixed_code"] != a["code"], a["seq"]

json.dump({"student": "emil", "attempts": A}, open(sys.argv[1], "w", encoding="utf8"), indent=1)
print(len(A))
