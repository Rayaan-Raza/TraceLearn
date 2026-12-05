import json, os
A = []
def add(p, att, label, note, code, fixed=None):
    A.append({"seq": len(A)+1, "problem": p, "attempt": att, "label": label, "note": note, "code": code.lstrip("\n"), "fixed_code": fixed.lstrip("\n") if fixed else None})

def rep(s, a, b):
    assert a in s, (a, s)
    return s.replace(a, b)

add("CP01",1,"CORRECT","passes", r'''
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

cp04_bad = r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    int a[100];
    for (int i = 0; i < n; i++) cin >> a[i];
    if (n == 0) {
        cout << "EMPTY" << endl;
    } else {
        cout << a[n - 1] << endl;
    }
    return 0;
}
'''
add("CP04",1,"CPP_ARRAY_BOUNDS","the array holds only 100 ints but n can be up to 1000, so reading the input writes past its end.", cp04_bad, rep(cp04_bad,"int a[100];","int a[1000];"))

cp04_2 = r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (int i = 0; i < n; i++) cin >> v[i];
    // last element
    cout << v[v.size() - 1] << endl;
    return 0;
}
'''
cp04_2f = rep(cp04_2, "    cout << v[v.size() - 1] << endl;", "    if (n == 0) cout << \"EMPTY\" << endl;\n    else cout << v[v.size() - 1] << endl;")
add("CP04",2,"OTHER_ERROR","the n = 0 case is not handled, so it never prints EMPTY and reads an element of an empty vector.", cp04_2, cp04_2f)

add("CP04",3,"CORRECT","passes", r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (int i = 0; i < n; i++) cin >> v[i];
    if (v.empty()) {
        cout << "EMPTY" << endl;
    } else {
        cout << v.back() << endl;
    }
    return 0;
}
''')

cp08 = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n, t;
    cin >> n;
    vector<int> nums(n);
    for (int i = 0; i < n; i++) cin >> nums[i];
    cin >> t;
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
cp08f = rep(cp08,"cout << nums[i] << endl;","cout << i << endl;")
add("CP08",1,"M02_INDEX_VALUE","prints the matching value instead of its 0-based position.", cp08, cp08f)
add("CP08",2,"CORRECT","passes", cp08f)

cp02 = r'''
#include <cstdio>

int main() {
    int n;
    scanf("%d", &n);
    if (n == 0) {
        printf("NONE\n");
        return 0;
    }
    int arr[1000];
    for (int i = 0; i < n; i++) scanf("%d", &arr[i]);
    int best = 0;
    for (int i = 1; i < n; i++) {
        if (arr[i] > arr[best]) best = i;
    }
    printf("%d\n", best);
    return 0;
}
'''
add("CP02",1,"M02_INDEX_VALUE","prints the position of the largest value instead of the value itself.", cp02, rep(cp02,'printf("%d\\n", best);','printf("%d\\n", arr[best]);'))

cp02b = r'''
#include <cstdio>

int main() {
    int n;
    scanf("%d", &n);
    if (n == 0) {
        printf("NONE\n");
        return 0;
    }
    int arr[1000];
    for (int i = 0; i < n; i++) scanf("%d", &arr[i]);
    int mx = 0;
    for (int i = 0; i < n; i++) {
        if (arr[i] > mx) mx = arr[i];
    }
    printf("%d\n", mx);
    return 0;
}
'''
add("CP02",2,"OTHER_ERROR","the running maximum starts at 0, so when every value is negative it prints 0.", cp02b, rep(cp02b,"int mx = 0;","int mx = arr[0];"))

cp11 = r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    for (int i = 0; i < n; i++) {
        cout << i << "\n";
    }
    return 0;
}
'''
add("CP11",1,"CPP_WRONG_LOOP_DIR","the loop counts up from 0 to n-1 but the task wants n-1 down to 0.", cp11, rep(cp11,"for (int i = 0; i < n; i++)","for (int i = n - 1; i >= 0; i--)"))

cp11b = rep(cp11,"for (int i = 0; i < n; i++)","for (int i = n - 1; i > 0; i--)")
add("CP11",2,"CPP_LOOP_BOUNDARY","the loop test uses > 0, so the final 0 is never printed.", cp11b, rep(cp11b,"i > 0;","i >= 0;"))

cp21 = r'''
#include <iostream>
using namespace std;

int a[1000];

int main() {
    int n;
    cin >> n;
    for (int i = 0; i < n; i++) cin >> a[i];
    cout << a[n - 1];
    for (int i = 0; i < n - 1; i++) {
        cout << " " << a[i];
    }
    cout << endl;
    return 0;
}
'''
add("CP21",1,"CPP_ARRAY_BOUNDS","the global array has room for 1000 values but n can be up to 100000.", cp21, rep(cp21,"int a[1000];","int a[100000];"))

cp21b = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> a(n);
    for (int i = 0; i < n; i++) cin >> a[i];

    // rotate right by one
    int last = a[n - 1];
    for (int i = 1; i < n; i++) {
        a[i] = a[i - 1];
    }
    a[0] = last;

    for (int i = 0; i < n; i++) {
        if (i > 0) cout << " ";
        cout << a[i];
    }
    cout << endl;
    return 0;
}
'''
add("CP21",2,"CPP_WRONG_LOOP_DIR","shifting forward from the front copies a[0] into every slot; the shift has to run from the back.", cp21b, rep(cp21b,"for (int i = 1; i < n; i++) {\n        a[i] = a[i - 1];","for (int i = n - 1; i >= 1; i--) {\n        a[i] = a[i - 1];"))

add("CP21",3,"CORRECT","passes", rep(cp21b,"for (int i = 1; i < n; i++) {\n        a[i] = a[i - 1];","for (int i = n - 1; i > 0; i--) {\n        a[i] = a[i - 1];"))

cp22 = r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n, k;
    cin >> n;
    vector<long long> v(n);
    for (auto &x : v) cin >> x;
    cin >> k;
    long long s = 0;
    for (int j = 0; j < k; j++) {
        s += v[n - j];
    }
    cout << s << "\n";
    return 0;
}
'''
add("CP22",1,"CPP_OFF_BY_ONE","counting back from the end starts at v[n] instead of v[n-1], so it adds the slot past the end and misses v[n-k].", cp22, rep(cp22,"v[n - j]","v[n - 1 - j]"))

add("CP22",2,"CORRECT","passes", r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n, k;
    cin >> n;
    vector<long long> v(n);
    for (auto &x : v) cin >> x;
    cin >> k;
    long long s = 0;
    for (int i = n - k; i < n; i++) {
        s += v[i];
    }
    cout << s << "\n";
    return 0;
}
''')

cp24 = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (int j = 0; j < n; j++) cin >> v[j];
    int i;
    cin >> i;
    if (i >= 0 && i <= n) {
        cout << v[i] << endl;
    } else {
        cout << "OUT_OF_RANGE" << endl;
    }
    return 0;
}
'''
add("CP24",1,"CPP_RANGE_CHECK","the validity check allows i == n, which is size() and not a valid index.", cp24, rep(cp24,"i <= n)","i < n)"))

cp16 = r'''
#include <iostream>
#include <algorithm>
using namespace std;

int main() {
    int n;
    cin >> n;
    int a[1001];
    for (int i = 0; i < n; i++) cin >> a[i];
    sort(a, a + n);
    cout << a[n / 2] << endl;
    return 0;
}
'''
add("CP16",1,"CPP_ARRAY_BOUNDS","the array is sized for about 1000 values but n can be up to 100000.", cp16, rep(cp16,"int a[1001];","static int a[100001];"))

cp16b = r'''
#include <iostream>
#include <vector>
#include <algorithm>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> a(n);
    for (int i = 0; i < n; i++) cin >> a[i];
    cout << a[n / 2] << endl;
    return 0;
}
'''
add("CP16",2,"OTHER_ERROR","the values are never sorted, so it prints whatever sits in the middle of the input.", cp16b, rep(cp16b,"    cout << a[n / 2] << endl;","    sort(a.begin(), a.end());\n    cout << a[n / 2] << endl;"))

cp14 = r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> vals(n);
    for (int i = 0; i < n; i++) cin >> vals[i];
    int k;
    cin >> k;
    sort(vals.begin(), vals.end());
    cout << vals[k] << endl;
    return 0;
}
'''
add("CP14",1,"CPP_OFF_BY_ONE","k counts from 1 but is used directly as a 0-based index, so it prints the (k+1)-th smallest.", cp14, rep(cp14,"vals[k]","vals[k - 1]"))

cp15 = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<long long> a(n);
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
add("CP15",1,"CPP_UNINITIALIZED_VAR","the counter cnt is never set to 0 before it is incremented and printed.", cp15, rep(cp15,"int cnt;","int cnt = 0;"))

cp13 = r'''
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (int i = 0; i < n; i++) cin >> v[i];
    sort(v.begin(), v.end());
    if (n < 2) {
        cout << "NONE" << endl;
    } else {
        cout << v[n - 2] << endl;
    }
    return 0;
}
'''
cp13f = rep(cp13, "    sort(v.begin(), v.end());\n", "    sort(v.begin(), v.end());\n    v.erase(unique(v.begin(), v.end()), v.end());\n    n = v.size();\n")
add("CP13",1,"OTHER_ERROR","duplicates are not removed, so when the maximum repeats it prints the maximum again instead of the second largest distinct value.", cp13, cp13f)

cp09 = r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    int total = 0;
    for (int i = 0; i < n; i++) {
        total += i * i;
    }
    cout << total << endl;
    return 0;
}
'''
add("CP09",1,"CPP_INT_OVERFLOW","the sum of squares (and i*i itself) goes past the int range for large n.", cp09, rep(rep(cp09,"int total = 0;","long long total = 0;"),"for (int i = 0;","for (long long i = 0;"))

add("CP09",2,"CORRECT","passes", r'''
#include <cstdio>

int main() {
    long long n;
    scanf("%lld", &n);
    long long total = 0;
    for (long long i = 0; i < n; i++) total += i * i;
    printf("%lld\n", total);
    return 0;
}
''')

cp03 = r'''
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
add("CP03",1,"M03_MISSING_RETURN","twice prints x*2 and returns 0, so main prints the doubled value and then 1.", cp03, rep(cp03,"    cout << x * 2 << endl;\n    return 0;","    return x * 2;"))

cp23 = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (int i = 0; i < n; i++) cin >> v[i];
    cout << "Answer: " << v[v.size() - 2] << endl;
    return 0;
}
'''
add("CP23",1,"OTHER_ERROR","extra 'Answer: ' text is printed before the number.", cp23, rep(cp23,'"Answer: " << ',''))

here = os.path.dirname(os.path.abspath(__file__))
out = os.path.join(here, "..", "student_lina.json")
json.dump({"student":"lina","attempts":A}, open(out,"w",encoding="utf8"), indent=1)
# write programs for testing
probs = {p["id"]: p for p in json.load(open(os.path.join(here,"..","problems_student_view.json"),encoding="utf8"))["problems"]}
tests = []
for a in A:
    for kind in ("code","fixed_code"):
        if a[kind] is None: continue
        fn = f"s{a['seq']:02d}_{kind}.cpp"
        open(os.path.join(here, fn),"w",encoding="utf8",newline="\n").write(a[kind])
        tests.append((fn, a["problem"], a["label"], kind))
with open(os.path.join(here,"run.sh"),"w",newline="\n") as f:
    f.write("set -u\ncd \"$(dirname \"$0\")\"\n")
    for fn,p,label,kind in tests:
        exp_pass = (kind=="fixed_code") or label=="CORRECT"
        res = []
        for ti,t in enumerate(probs[p]["visible_tests"]):
            open(os.path.join(here,f"{p}_{ti}.in"),"w",newline="\n").write(t["input"])
            open(os.path.join(here,f"{p}_{ti}.out"),"w",newline="\n").write(t["expected_output"])
        f.write(f"g++ -std=c++17 -O2 -w {fn} -o x 2>/dev/null || echo 'COMPILE FAIL {fn}'\nok=1\n")
        for ti in range(len(probs[p]["visible_tests"])):
            f.write(f"diff -bB <(timeout 2 ./x < {p}_{ti}.in) {p}_{ti}.out >/dev/null || ok=0\n")
        f.write(f"echo \"{fn} {label} expect_pass={exp_pass} visible_ok=$ok\"\n")
print(len(A))
