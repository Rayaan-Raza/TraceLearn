import json, os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "student_ravi.json")
A = []
def add(problem, attempt, label, note, code, fixed=None):
    A.append({"seq": len(A) + 1, "problem": problem, "attempt": attempt, "label": label,
              "note": note, "code": code.lstrip("\n"), "fixed_code": fixed.lstrip("\n") if fixed else None})

# 1 CP01 correct
add("CP01", 1, "CORRECT", "passes", r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    int sum = 0;
    for (int i = 0; i < n; i++) {
        sum += i;
    }
    cout << sum << endl;
    return 0;
}
''')

# 2 CP02 M02
cp02_bug = r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    if (n == 0) {
        cout << "NONE" << endl;
        return 0;
    }
    vector<int> a(n);
    for (int i = 0; i < n; i++) cin >> a[i];
    int best = 0;
    for (int i = 1; i < n; i++) {
        if (a[i] > a[best]) best = i;
    }
    cout << best << endl;
    return 0;
}
'''
add("CP02", 1, "M02_INDEX_VALUE", "Prints the position of the largest value instead of the value itself.",
    cp02_bug, cp02_bug.replace("cout << best << endl;", "cout << a[best] << endl;"))

# 3 CP02 correct
add("CP02", 2, "CORRECT", "passes", cp02_bug.replace("cout << best << endl;", "cout << a[best] << endl;"))

# 4 CP03 M03
cp03_bug = r'''
#include <iostream>
using namespace std;

int twice(int x) {
    cout << x * 2 << endl;
    return 0;
}

int main() {
    int x;
    cin >> x;
    cout << twice(x) + 1 << endl;
    return 0;
}
'''
cp03_fix = r'''
#include <iostream>
using namespace std;

int twice(int x) {
    return x * 2;
}

int main() {
    int x;
    cin >> x;
    cout << twice(x) + 1 << endl;
    return 0;
}
'''
add("CP03", 1, "M03_MISSING_RETURN", "twice prints x*2 and returns 0, so main prints the doubled value and then 1.", cp03_bug, cp03_fix)

# 5-7 CP05
cp05_a1 = r'''
#include <stdio.h>

int main() {
    int x;
    scanf("%d", &x);
    // closed range 1..10
    if (1 <= x <= 10) {
        printf("IN\n");
    } else {
        printf("OUT\n");
    }
    return 0;
}
'''
add("CP05", 1, "CPP_RANGE_CHECK", "Uses the chained comparison 1 <= x <= 10, which is always true, so every x prints IN.",
    cp05_a1, cp05_a1.replace("if (1 <= x <= 10)", "if (1 <= x && x <= 10)"))
cp05_a2 = r'''
#include <stdio.h>

int main() {
    int x;
    scanf("%d", &x);
    // closed range 1..10
    if (x > 1 && x <= 10) {
        printf("IN\n");
    } else {
        printf("OUT\n");
    }
    return 0;
}
'''
add("CP05", 2, "CPP_RANGE_CHECK", "The lower edge uses x > 1, so x = 1 is wrongly reported as OUT.",
    cp05_a2, cp05_a2.replace("x > 1 &&", "x >= 1 &&"))
add("CP05", 3, "CORRECT", "passes", cp05_a2.replace("x > 1 &&", "x >= 1 &&"))

# 8 CP06 assign
cp06 = r'''
#include <iostream>
using namespace std;

int main() {
    int x;
    cin >> x;
    if (x = 0)
        cout << "ZERO" << endl;
    else
        cout << "NONZERO" << endl;
    return 0;
}
'''
add("CP06", 1, "CPP_ASSIGN_VS_COMPARE", "The condition assigns 0 to x instead of comparing, so it always prints NONZERO.",
    cp06, cp06.replace("if (x = 0)", "if (x == 0)"))

# 9-11 CP08
cp08_a1 = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n, t;
    cin >> n;
    vector<int> v(n);
    for (int i = 0; i < n; i++) cin >> v[i];
    cin >> t;

    int pos = -1;
    for (int i = 0; i < n; i++) {
        if (v[i] == t) {
            pos = i;
            break;
        }
    }
    if (pos == -1) cout << "NOT FOUND" << endl;
    else cout << v[pos] << endl;
    return 0;
}
'''
cp08_ok = cp08_a1.replace("else cout << v[pos] << endl;", "else cout << pos << endl;")
add("CP08", 1, "M02_INDEX_VALUE", "Prints the matching value v[pos] instead of its 0-based position.", cp08_a1, cp08_ok)
cp08_a2 = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n, t;
    cin >> n;
    vector<int> v(n);
    for (int k = 0; k < n; k++) cin >> v[k];
    cin >> t;

    int pos = -1;
    int k = 0;
    for (int i = 0; k < n; i++) {
        if (v[i] == t) {
            pos = i;
            break;
        }
    }
    if (pos == -1) cout << "NOT FOUND" << endl;
    else cout << pos << endl;
    return 0;
}
'''
add("CP08", 2, "CPP_STALE_EXIT", "The search loop tests k < n but only i changes, so when t is absent it runs past the end.",
    cp08_a2, cp08_a2.replace("for (int i = 0; k < n; i++)", "for (int i = 0; i < n; i++)"))
add("CP08", 3, "CORRECT", "passes", cp08_ok)

# 12 CP09 overflow
cp09 = r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    int total = 0;
    for (int i = 0; i < n; i++) {
        total += i * i;
    }
    cout << total << "\n";
}
'''
cp09_fix = r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    long long total = 0;
    for (long long i = 0; i < n; i++) {
        total += i * i;
    }
    cout << total << "\n";
}
'''
add("CP09", 1, "CPP_INT_OVERFLOW", "The sum and i*i are int, so for large n (up to 100000) the total overflows.", cp09, cp09_fix)

# 13 CP14 other
cp14 = r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n, k;
    cin >> n;
    vector<int> a(n);
    for (auto &x : a) cin >> x;
    cin >> k;
    // k-th smallest, counting from 1
    cout << a[k - 1] << endl;
    return 0;
}
'''
add("CP14", 1, "OTHER_ERROR", "Never sorts the values, so it prints the k-th value in input order rather than the k-th smallest.",
    cp14, cp14.replace("    cin >> k;\n", "    cin >> k;\n    sort(a.begin(), a.end());\n"))

# 14 CP15 uninit
cp15 = r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    long long a[100005];
    for (int i = 0; i < n; i++) cin >> a[i];
    long long t;
    cin >> t;
    int cnt;
    for (int i = 0; i < n; i++) {
        if (a[i] == t) cnt++;
    }
    cout << cnt << endl;
    return 0;
}
'''
add("CP15", 1, "CPP_UNINITIALIZED_VAR", "The counter cnt is never set to 0 before it is incremented.",
    cp15, cp15.replace("int cnt;", "int cnt = 0;"))

# 15 CP16 off by one
cp16 = r'''
#include <cstdio>
#include <algorithm>
#include <vector>
using namespace std;

int main() {
    int n;
    scanf("%d", &n);
    vector<int> v(n);
    for (int i = 0; i < n; i++) scanf("%d", &v[i]);
    sort(v.begin(), v.end());
    int mid = (n + 1) / 2;
    printf("%d\n", v[mid]);
    return 0;
}
'''
add("CP16", 1, "CPP_OFF_BY_ONE", "The middle index is computed as (n+1)/2, one past the real middle n/2.",
    cp16, cp16.replace("int mid = (n + 1) / 2;", "int mid = n / 2;"))

# 16 CP20 other
cp20 = r'''
#include <iostream>
using namespace std;

int gcd(int a, int b) {
    while (b != 0) {
        int r = a % b;
        a = b;
        b = r;
    }
    return a;
}

int main() {
    int a, b;
    cin >> a >> b;
    cout << gcd(a, b) << endl;
    return 0;
}
'''
add("CP20", 1, "OTHER_ERROR", "Prints gcd(a, b) but the task asks for gcd(a, b) + 1.",
    cp20, cp20.replace("cout << gcd(a, b) << endl;", "cout << gcd(a, b) + 1 << endl;"))

# 17-18 CP24
cp24_a1 = r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> nums(n);
    for (int j = 0; j < n; j++) cin >> nums[j];
    int i;
    cin >> i;
    if (i >= 0 && i <= n) {
        cout << nums[i] << endl;
    } else {
        cout << "OUT_OF_RANGE" << endl;
    }
    return 0;
}
'''
cp24_ok = cp24_a1.replace("i >= 0 && i <= n", "i >= 0 && i < n")
add("CP24", 1, "CPP_RANGE_CHECK", "The validity check uses i <= n, so i = size() is accepted and read out of range.", cp24_a1, cp24_ok)
cp24_a2 = cp24_ok.replace('"OUT_OF_RANGE"', '"OUT OF RANGE"')
add("CP24", 2, "OTHER_ERROR", "Prints OUT OF RANGE with spaces instead of the required OUT_OF_RANGE.", cp24_a2, cp24_ok)

# 19-21 CP25
cp25_a1 = r'''
#include <iostream>
using namespace std;

int main() {
    int score;
    cin >> score;

    if (score >= 0 || score <= 100) {
        if (score >= 90 && score <= 100) cout << "A" << endl;
        else if (score >= 80 && score <= 89) cout << "B" << endl;
        else if (score >= 70 && score <= 79) cout << "C" << endl;
        else if (score >= 60 && score <= 69) cout << "D" << endl;
        else if (score >= 0 && score <= 59) cout << "F" << endl;
    } else {
        cout << "INVALID" << endl;
    }
    return 0;
}
'''
cp25_ok = cp25_a1.replace("score >= 0 || score <= 100", "score >= 0 && score <= 100")
add("CP25", 1, "CPP_RANGE_CHECK", "The validity test uses || instead of &&, so out-of-range scores never reach INVALID.", cp25_a1, cp25_ok)
cp25_a2 = cp25_ok.replace("    int score;\n    cin >> score;", "    int score;\n    cout << \"Enter score: \";\n    cin >> score;")
add("CP25", 2, "OTHER_ERROR", "Prints an 'Enter score: ' prompt before the answer, so the output does not match.", cp25_a2, cp25_ok)
add("CP25", 3, "CORRECT", "passes", cp25_ok)

# 22-23 CP27
cp27 = r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int t;
    scanf("%d", &t);
    if (t <= 0) {
        puts("SOLID");
    } else if (t >= 1 && t < 99) {
        puts("LIQUID");
    } else {
        puts("GAS");
    }
    return 0;
}
'''
cp27_ok = cp27.replace("t >= 1 && t < 99", "t >= 1 && t <= 99")
add("CP27", 1, "CPP_RANGE_CHECK", "The LIQUID band uses t < 99, so t = 99 is printed as GAS.", cp27, cp27_ok)
add("CP27", 2, "CORRECT", "passes", cp27_ok)

# 24-25 CP28
cp28_a1 = r'''
#include <iostream>
using namespace std;

int main() {
    int age;
    cin >> age;
    int price;
    if (age < 0) price = -1;
    else if (0 <= age <= 5) price = 0;
    else if (6 <= age <= 17) price = 7;
    else if (18 <= age <= 64) price = 12;
    else price = 8;
    cout << price << endl;
    return 0;
}
'''
cp28_ok = r'''
#include <iostream>
using namespace std;

int main() {
    int age;
    cin >> age;
    int price;
    if (age < 0) price = -1;
    else if (0 <= age && age <= 5) price = 0;
    else if (6 <= age && age <= 17) price = 7;
    else if (18 <= age && age <= 64) price = 12;
    else price = 8;
    cout << price << endl;
    return 0;
}
'''
add("CP28", 1, "CPP_RANGE_CHECK", "Uses chained comparisons like 0 <= age <= 5, which are true for every non-negative age, so all print 0.", cp28_a1, cp28_ok)
cp28_a2 = cp28_ok.replace("age <= 17) price = 7;", "age <= 17) price = 8;").replace("else price = 8;", "else price = 7;")
add("CP28", 2, "OTHER_ERROR", "Swapped the prices: ages 6 to 17 get 8 and ages 65+ get 7.", cp28_a2, cp28_ok)

assert len(A) == 25
with open(OUT, "w", encoding="utf8") as f:
    json.dump({"student": "ravi", "attempts": A}, f, indent=1)
print("wrote", len(A))
