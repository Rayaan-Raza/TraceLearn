import json, os, collections
os.chdir(os.path.dirname(os.path.abspath(__file__)))
A=[]
def add(p,a,l,note,code,fixed=None):
    A.append({"seq":len(A)+1,"problem":p,"attempt":a,"label":l,"note":note,"code":code.lstrip("\n"),"fixed_code":fixed.lstrip("\n") if fixed else None})

def rep(s, old, new):
    assert old in s, old
    return s.replace(old, new)

cp07_bug=r'''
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
add("CP07",1,"CPP_MISSING_BASE_CASE","The base case only stops at n == 1, so factorial(0) keeps recursing into negative numbers and never stops.",cp07_bug,rep(cp07_bug,"if (n == 1)","if (n <= 1)"))
add("CP07",2,"CORRECT","passes",rep(cp07_bug,"if (n == 1)","if (n <= 1)"))

cp36_bug=r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    long long n;
    cin >> n;
    int steps = 0;
    while (n > 0) {
        int half = n / 2;
        steps++;
    }
    cout << steps << "\n";
    return 0;
}
'''
add("CP36",1,"CPP_STALE_EXIT","The loop tests n but the body only stores n/2 in a new variable, so n never shrinks and the loop runs forever for n > 0.",cp36_bug,rep(cp36_bug,"int half = n / 2;","n = n / 2;"))
cp36_ok=r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    long long n;
    cin >> n;
    int steps = 0;
    while (n > 0) {
        n = n / 2;
        steps++;
    }
    cout << steps << "\n";
    return 0;
}
'''
add("CP36",2,"CORRECT","passes",cp36_ok)

cp09_a1=r'''
#include <cstdio>

int main() {
    int n;
    scanf("%d", &n);
    int sum = 0;
    for (int i = 0; i < n; i++) {
        sum += i * i;
    }
    printf("%d\n", sum);
    return 0;
}
'''
cp09_a1_fix=r'''
#include <cstdio>

int main() {
    int n;
    scanf("%d", &n);
    long long sum = 0;
    for (long long i = 0; i < n; i++) {
        sum += i * i;
    }
    printf("%lld\n", sum);
    return 0;
}
'''
add("CP09",1,"CPP_INT_OVERFLOW","The sum and i*i are int, so for large n the sum of squares goes past the int limit and wraps.",cp09_a1,cp09_a1_fix)
cp09_a2=r'''
#include <cstdio>

int main() {
    int n;
    scanf("%d", &n);
    long long sum = 0;
    // sum of squares 0..n-1
    for (int i = 0; i < n; i++) {
        sum += i * i;
    }
    printf("%lld\n", sum);
    return 0;
}
'''
add("CP09",2,"CPP_INT_OVERFLOW","The sum is long long now but i * i is still computed in int, which overflows once i passes about 46340.",cp09_a2,rep(cp09_a2,"sum += i * i;","sum += (long long)i * i;"))
add("CP09",3,"CORRECT","passes",rep(cp09_a2,"sum += i * i;","sum += 1LL * i * i;"))

cp01_bug=r'''
#include <iostream>
using namespace std;

int main()
{
    int n;
    cin >> n;
    int total = 0;
    for (int i = 0; i <= n; i++)
        total += i;
    cout << total << endl;
}
'''
add("CP01",1,"CPP_LOOP_BOUNDARY","The loop uses i <= n so it also adds n, but the bound is exclusive.",cp01_bug,rep(cp01_bug,"i <= n","i < n"))

cp33_bug=r'''
#include <iostream>
using namespace std;

long long sum_to(int n) {
    long long rest = sum_to(n - 1);
    if (n <= 0) {
        return 0;
    }
    return n + rest;
}

int main() {
    int n;
    cin >> n;
    cout << sum_to(n) << endl;
    return 0;
}
'''
cp33_fix=r'''
#include <iostream>
using namespace std;

long long sum_to(int n) {
    if (n <= 0) {
        return 0;
    }
    long long rest = sum_to(n - 1);
    return n + rest;
}

int main() {
    int n;
    cin >> n;
    cout << sum_to(n) << endl;
    return 0;
}
'''
add("CP33",1,"CPP_MISSING_BASE_CASE","The recursive call happens before the n <= 0 check, so the base case is never reached and the recursion never ends.",cp33_bug,cp33_fix)
cp33_ok=r'''
#include <iostream>
using namespace std;

long long sum_to(int n) {
    if (n <= 0) return 0;
    return n + sum_to(n - 1);
}

int main() {
    int n;
    cin >> n;
    cout << sum_to(n) << endl;
    return 0;
}
'''
add("CP33",2,"CORRECT","passes",cp33_ok)

cp38_bug=r'''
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
add("CP38",1,"CPP_STALE_EXIT","x is read once before the loop and never read again inside it, so the loop never sees the -1 and runs forever.",cp38_bug,rep(cp38_bug,"        sum += x;\n","        sum += x;\n        cin >> x;\n"))
cp38_ok=r'''
#include <iostream>
using namespace std;

int main() {
    int x;
    int count = 0, sum = 0;
    while (cin >> x && x != -1) {
        count++;
        sum += x;
    }
    cout << count << " " << sum << endl;
    return 0;
}
'''
add("CP38",2,"CORRECT","passes",cp38_ok)

cp34_a1=r'''
#include <bits/stdc++.h>
using namespace std;

int power(int base, int exponent) {
    if (exponent == 0) return 1;
    return base * power(base, exponent - 1);
}

int main() {
    int b, e;
    cin >> b >> e;
    cout << power(b, e) << endl;
}
'''
add("CP34",1,"CPP_INT_OVERFLOW","power returns int, so results like 10^18 are far beyond the int range and overflow.",cp34_a1,rep(cp34_a1,"int power(int base, int exponent)","long long power(int base, int exponent)"))
cp34_a2=r'''
#include <bits/stdc++.h>
using namespace std;

long long power(long long base, int exponent) {
    if (exponent == 1) return base;
    return base * power(base, exponent - 1);
}

int main() {
    long long b;
    int e;
    cin >> b >> e;
    cout << power(b, e) << endl;
}
'''
add("CP34",2,"CPP_MISSING_BASE_CASE","The only stop is exponent == 1, so an exponent of 0 goes to -1, -2, ... and never reaches a base case.",cp34_a2,rep(cp34_a2,"if (exponent == 1) return base;","if (exponent == 0) return 1;"))

cp05_bug=r'''
#include <iostream>
using namespace std;

int main() {
    int x;
    cin >> x;
    if (x > 1 && x <= 10) {
        cout << "IN" << endl;
    } else {
        cout << "OUT" << endl;
    }
    return 0;
}
'''
add("CP05",1,"CPP_RANGE_CHECK","The lower test uses x > 1, so x = 1 prints OUT even though the range is closed.",cp05_bug,rep(cp05_bug,"x > 1 &&","x >= 1 &&"))

cp29_bug=r'''
#include <iostream>
using namespace std;

int main() {
    int x;
    cin >> x;
    if (x = 0)
        cout << "ZERO" << endl;
    else if (x > 0)
        cout << "POSITIVE" << endl;
    else
        cout << "NEGATIVE" << endl;
    return 0;
}
'''
add("CP29",1,"CPP_ASSIGN_VS_COMPARE","if (x = 0) assigns 0 to x instead of comparing, so the ZERO branch never runs and every input prints NEGATIVE.",cp29_bug,rep(cp29_bug,"if (x = 0)","if (x == 0)"))

cp20_a1=r'''
#include <iostream>
using namespace std;

int gcd(int a, int b) {
    // euclid
    while (b != 0) {
        int r = a % b;
        a = b;
    }
    return a;
}

int main() {
    int a, b;
    cin >> a >> b;
    cout << gcd(a, b) + 1 << endl;
    return 0;
}
'''
add("CP20",1,"CPP_STALE_EXIT","The loop checks b != 0 but b is never given the remainder, so b never changes and the loop does not end.",cp20_a1,rep(cp20_a1,"        a = b;\n","        a = b;\n        b = r;\n"))
cp20_a2=r'''
#include <iostream>
using namespace std;

int gcd(int a, int b) {
    while (b != 0) {
        int r = a % b;
        a = b;
        b = r;
    }
    cout << a << endl;
    return a;
}

int main() {
    int a, b;
    cin >> a >> b;
    cout << gcd(a, b) + 1 << endl;
    return 0;
}
'''
add("CP20",2,"M03_MISSING_RETURN","gcd prints its result inside the function as well as returning it, so an extra line with the plain gcd appears before the expected answer.",cp20_a2,rep(cp20_a2,"    cout << a << endl;\n",""))

cp35_bug=r'''
#include <iostream>
using namespace std;

int fib(int n) {
    if (n <= 0) return 1;
    if (n == 1) return 1;
    return fib(n - 1) + fib(n - 2);
}

int main() {
    int n;
    cin >> n;
    cout << fib(n) << endl;
}
'''
add("CP35",1,"OTHER_ERROR","The n <= 0 base case returns 1 instead of 0, so the whole series is shifted (fib(0) prints 1, fib(10) prints 89).",cp35_bug,rep(cp35_bug,"if (n <= 0) return 1;","if (n <= 0) return 0;"))

cp37_a1=r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (int i = 0; i < n; i++) cin >> v[i];
    int t;
    cin >> t;
    for (int i = n - 1; i >= 0; i--) {
        if (v[i] == t) {
            cout << i + 1 << endl;
            return 0;
        }
    }
    cout << "NOT FOUND" << endl;
    return 0;
}
'''
add("CP37",1,"CPP_OFF_BY_ONE","It prints i + 1, a 1-based position, but positions are 0-based.",cp37_a1,rep(cp37_a1,"cout << i + 1 << endl;","cout << i << endl;"))
cp37_a2=rep(rep(cp37_a1,"cout << i + 1 << endl;","cout << i << endl;"),'"NOT FOUND"','"Not Found"')
add("CP37",2,"OTHER_ERROR","The absent case prints Not Found instead of NOT FOUND, so the output does not match.",cp37_a2,rep(cp37_a2,'"Not Found"','"NOT FOUND"'))

cp13_bug=r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<long long> a(n);
    for (auto &x : a) cin >> x;
    sort(a.begin(), a.end());
    if (n < 2) {
        cout << "NONE" << endl;
        return 0;
    }
    cout << a[n - 2] << endl;
    return 0;
}
'''
cp13_fix=rep(cp13_bug,"    sort(a.begin(), a.end());\n","    sort(a.begin(), a.end());\n    a.erase(unique(a.begin(), a.end()), a.end());\n    n = a.size();\n")
add("CP13",1,"OTHER_ERROR","It ignores the distinct requirement and takes the second-to-last sorted value, so a repeated maximum gives the wrong answer.",cp13_bug,cp13_fix)

cp02_bug=r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    if (n == 0) {
        cout << "NONE" << endl;
        return 0;
    }
    int mx = 0;
    for (int i = 0; i < n; i++) {
        int x;
        cin >> x;
        if (x > mx) mx = x;
    }
    cout << mx << endl;
    return 0;
}
'''
add("CP02",1,"OTHER_ERROR","The maximum starts at 0, so when every value is negative it prints 0 instead of the largest value.",cp02_bug,rep(cp02_bug,"int mx = 0;","int mx = -1000001;"))

cp30_bug=r'''
#include <iostream>
#include <string>
using namespace std;

int main() {
    string s;
    cin >> s;
    if (s.length() >= 8)
        cout << "OK" << endl;
    else
        cout << "TOO SHORT" << endl;
    return 0;
}
'''
add("CP30",1,"OTHER_ERROR","cin >> s stops at the first space, so lines with spaces are measured too short.",cp30_bug,rep(cp30_bug,"cin >> s;","getline(cin, s);"))

cp20_ok=rep(cp20_a2,"    cout << a << endl;\n","")
add("CP20",3,"CORRECT","passes",cp20_ok)

out=__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "student_sam.json")
json.dump({"student":"sam","attempts":A},open(out,"w",encoding="utf8"),indent=1)
print(len(A),collections.Counter(a["label"] for a in A),sorted(set(a["problem"] for a in A)),len(set(a["problem"] for a in A)))
for a in A:
    open(f"s{a['seq']:02d}_{a['problem']}.cpp","w",newline="\n").write(a["code"])
    if a["fixed_code"]: open(f"f{a['seq']:02d}_{a['problem']}.cpp","w",newline="\n").write(a["fixed_code"])
