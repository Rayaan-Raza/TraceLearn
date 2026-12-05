import json, sys
A = []
def add(problem, label, note, code, fix=None):
    att = sum(1 for a in A if a["problem"] == problem) + 1
    A.append({"seq": len(A) + 1, "problem": problem, "attempt": att, "label": label,
              "note": note, "code": code.lstrip("\n"), "fixed_code": fix.lstrip("\n") if fix else None})

def sub(code, old, new):
    assert code.count(old) == 1, old
    return code.replace(old, new)

# 1 CP01
c = r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    int s = 0;
    // add the numbers
    for (int i = 0; i <= n; i++) {
        s = s + i;
    }
    cout << s << endl;
    return 0;
}
'''
f = sub(c, "i <= n", "i < n")
add("CP01", "CPP_LOOP_BOUNDARY", "my loop went all the way to n and added n too, got 15 not 10", c, f)
add("CP01", "CORRECT", "passes", f)

# 3 CP02
c = r'''
#include <iostream>
using namespace std;

int main()
{
    int n;
    cin >> n;
    if (n == 0)
    {
        cout << "NONE" << endl;
        return 0;
    }
    int m;
    int x;
    // find the biggest
    for (int i = 0; i < n; i++)
    {
        cin >> x;
        if (x > m)
        {
            m = x;
        }
    }
    cout << m << endl;
    return 0;
}
'''
f = sub(c, "int m;", "int m = -1000000;")
add("CP02", "CPP_UNINITIALIZED_VAR", "i never gave m a starting value before comparing with it", c, f)

# 4 CP03
c = r'''
#include <iostream>
using namespace std;

int twice(int x) {
    cout << x * 2;
    return 0;
}

int main() {
    int x;
    cin >> x;
    cout << twice(x) + 1 << endl;
    return 0;
}
'''
f = sub(c, "    cout << x * 2;\n    return 0;\n", "    return x * 2;\n")
add("CP03", "M03_MISSING_RETURN", "the function printed x*2 and gave back 0, so it showed 81 for 4", c, f)
add("CP03", "CORRECT", "passes", f)

# 6 CP05
c = r'''
#include <iostream>
using namespace std;
int main() {
    int x;
    cin >> x;
    if (1 <= x <= 10) {
        cout << "IN" << endl;
    } else {
        cout << "OUT" << endl;
    }
    return 0;
}
'''
f = sub(c, "1 <= x <= 10", "x >= 1 && x <= 10")
add("CP05", "CPP_RANGE_CHECK", "wrote 1 <= x <= 10 like in maths, 0 still says IN", c, f)

# 7 CP06
c = r'''
#include <iostream>
using namespace std;

int main()
{
    int x;
    cin >> x;
    if (x = 0)
        cout << "ZERO" << endl;
    else
        cout << "NONZERO" << endl;
    return 0;
}
'''
f = sub(c, "x = 0", "x == 0")
add("CP06", "CPP_ASSIGN_VS_COMPARE", "used one = in the if, so 0 says NONZERO", c, f)

# 8 CP07
c = r'''
#include <iostream>
using namespace std;

long long factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}

int main() {
    int n;
    cout << "Enter a number: ";
    cin >> n;
    cout << factorial(n) << endl;
    return 0;
}
'''
f = sub(c, '    cout << "Enter a number: ";\n', "")
add("CP07", "OTHER_ERROR", "kept the Enter a number message from the lecture example, the checker does not want it", c, f)
add("CP07", "CORRECT", "passes", f)

# 10 CP10
c = r'''
#include <iostream>
using namespace std;

int main() {
    int n, k;
    cin >> n >> k;
    int c = 0;
    // check every number
    for (int i = 0; i <= n; i++) {
        if (i % k == 0) {
            c++;
        }
    }
    cout << c << endl;
}
'''
f = sub(c, "i <= n", "i < n")
add("CP10", "CPP_LOOP_BOUNDARY", "loop checked n as well, so 1 1 gives 2 and 0 4 gives 1", c, f)

# 11 CP09
c = r'''
#include <iostream>
using namespace std;

int main() {
    int n, i, s;
    cin >> n;
    s = 0;
    for (i = 0; i < n; i++) {
        s = s + i * i;
    }
    cout << s << endl;
    return 0;
}
'''
f = sub(c, "int n, i, s;", "long long n, i, s;")
add("CP09", "CPP_INT_OVERFLOW", "used int for the sum, it is fine for small n but too big when n is large", c, f)

# 12 CP14
c = r'''
#include <iostream>
#include <vector>
#include <algorithm>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (int i = 0; i < n; i++) {
        cin >> v[i];
    }
    int k;
    cin >> k;
    sort(v.begin(), v.end());
    cout << v[k] << endl;
    return 0;
}
'''
f = sub(c, "v[k]", "v[k - 1]")
add("CP14", "CPP_OFF_BY_ONE", "used v[k] but k counts from 1, got the next one up", c, f)
add("CP14", "CORRECT", "passes", f)

# 14 CP13
c = r'''
#include <iostream>
#include <vector>
#include <algorithm>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (int i = 0; i < n; i++)
        cin >> v[i];
    sort(v.begin(), v.end());
    if (v.size() < 2) {
        cout << "NONE" << endl;
    } else {
        cout << v[v.size() - 2] << endl;
    }
    return 0;
}
'''
f = sub(c, "    sort(v.begin(), v.end());\n", "    sort(v.begin(), v.end());\n    v.erase(unique(v.begin(), v.end()), v.end());\n")
add("CP13", "OTHER_ERROR", "forgot the distinct part, 4 4 4 1 gives 4 because the 4s are counted again", c, f)

# 15 CP18
c = r'''
#include <iostream>
using namespace std;

int largest_of_three(int a, int b, int c) {
    int m = a;
    if (b > m) m = b;
    if (c > m) m = c;
    cout << m << endl;
    return 0;
}

int main() {
    int a, b, c;
    cin >> a >> b >> c;
    cout << largest_of_three(a, b, c) + 1 << endl;
    return 0;
}
'''
f = sub(c, "    cout << m << endl;\n    return 0;\n", "    return m;\n")
add("CP18", "M03_MISSING_RETURN", "showed the biggest inside the function and gave back 0, so it prints 9 then 1", c, f)

# 16 CP20
c = r'''
#include <iostream>
using namespace std;

int gcd(int a, int b)
{
    // euclid
    while (b != 0)
    {
        a = b;
        b = a % b;
    }
    return a;
}

int main()
{
    int a, b;
    cin >> a >> b;
    cout << gcd(a, b) + 1 << endl;
    return 0;
}
'''
f = sub(c, "        a = b;\n        b = a % b;\n", "        int t = b;\n        b = a % b;\n        a = t;\n")
add("CP20", "OTHER_ERROR", "changed a before working out a % b, so b always turns 0 straight away", c, f)

# 17 CP22
c = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n, k;
    cin >> n;
    vector<int> v(n);
    for (int i = 0; i < n; i++) {
        cin >> v[i];
    }
    cin >> k;
    long long s = 0;
    // add the last k
    for (int i = n - k + 1; i < n; i++) {
        s = s + v[i];
    }
    cout << s << endl;
    return 0;
}
'''
f = sub(c, "int i = n - k + 1;", "int i = n - k;")
add("CP22", "CPP_OFF_BY_ONE", "started the loop at n-k+1, so it only adds k-1 numbers", c, f)

# 18 CP23
c = r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    int a[100000];
    for (int i = 0; i < n; i++)
        cin >> a[i];
    cout << a[n - 1] << endl;
    return 0;
}
'''
f = sub(c, "a[n - 1]", "a[n - 2]")
add("CP23", "CPP_OFF_BY_ONE", "a[n-1] is already the last one, i needed one before it", c, f)
add("CP23", "CORRECT", "passes", f)

# 20 CP16
c = r'''
#include <iostream>
#include <vector>
#include <algorithm>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (int i = 0; i < n; i++) {
        cin >> v[i];
    }
    sort(v.begin(), v.end());
    // middle one, n is odd
    cout << v[n / 2] << endl;
    return 0;
}
'''
add("CP16", "CORRECT", "passes", c)

# 21 CP27
c = r'''
#include <iostream>
using namespace std;

int main() {
    int t;
    cin >> t;
    if (t <= 0) {
        cout << "SOLID" << endl;
    }
    else if (t >= 1 && t <= 99) {
        cout << "LIQIUD" << endl;
    }
    else {
        cout << "GAS" << endl;
    }
    return 0;
}
'''
f = sub(c, "LIQIUD", "LIQUID")
add("CP27", "OTHER_ERROR", "spelled LIQUID wrong", c, f)

# 22 CP31
c = r'''
#include <iostream>
using namespace std;

int main() {
    int x, p, q;
    cin >> x >> p >> q;
    if (x % p == 0 || x % q == 0) {
        cout << "YES" << endl;
    } else {
        cout << "NO" << endl;
    }
    return 0;
}
'''
f = sub(c, "||", "&&")
add("CP31", "OTHER_ERROR", "used or instead of and, 12 3 5 says YES", c, f)

# 23 CP32
c = r'''
#include <iostream>
#include <string>
using namespace std;

int main() {
    string s;
    getline(cin, s);
    char c = s[0];
    if (c = 'a' || c == 'e' || c == 'i' || c == 'o' || c == 'u' ||
        c == 'A' || c == 'E' || c == 'I' || c == 'O' || c == 'U') {
        cout << "VOWEL" << endl;
    } else {
        cout << "CONSONANT" << endl;
    }
    return 0;
}
'''
f = sub(c, "c = 'a'", "c == 'a'")
add("CP32", "CPP_ASSIGN_VS_COMPARE", "missed one = on the first letter, now everything is VOWEL", c, f)

# 24 CP38
c = r'''
#include <iostream>
using namespace std;

int main() {
    int x;
    int c = 0;
    int s;
    cin >> x;
    while (x != -1) {
        c = c + 1;
        s = s + x;
        cin >> x;
    }
    cout << c;
    cout << " ";
    cout << s;
    cout << endl;
    return 0;
}
'''
f = sub(c, "    int s;\n", "    int s = 0;\n")
add("CP38", "CPP_UNINITIALIZED_VAR", "set c to 0 but forgot to set s to 0, the sum comes out weird", c, f)
add("CP38", "CORRECT", "passes", f)

assert len(A) == 25
json.dump({"student": "aisha", "attempts": A}, open(sys.argv[1], "w", encoding="utf8"), indent=1)
from collections import Counter
print(Counter(a["label"] for a in A))
print(len(set(a["problem"] for a in A)), "problems")
