import json, os
OUT = __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "student_noor.json")
A = []
def add(p, att, label, note, code, fixed=None):
    A.append({"seq": len(A) + 1, "problem": p, "attempt": att, "label": label, "note": note,
              "code": code.lstrip("\n"), "fixed_code": fixed.lstrip("\n") if fixed else None})

cp01 = r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    // sum of 0..n-1
    int sum = n * (n + 1) / 2;
    cout << sum << endl;
    return 0;
}
'''
add("CP01", 1, "OTHER_ERROR", "Uses the formula n(n+1)/2, which sums 0..n instead of 0..n-1.",
    cp01, cp01.replace("n * (n + 1) / 2", "n * (n - 1) / 2"))

cp11 = r'''
#include <bits/stdc++.h>
using namespace std;
int main(){
    int n; cin>>n;
    for(int i=0;i<n;i++){
        cout<<i<<"\n";
    }
    return 0;
}
'''
add("CP11", 1, "CPP_WRONG_LOOP_DIR", "Prints 0 up to n-1 instead of n-1 down to 0.",
    cp11, cp11.replace("for(int i=0;i<n;i++)", "for(int i=n-1;i>=0;i--)"))

cp02 = r'''
#include <iostream>
#include <vector>
using namespace std;
int main(){
    int n;
    cin >> n;
    vector<int> v(n);
    for (int i = 0; i < n; i++) cin >> v[i];
    int best = -1000000;
    for (int i = 0; i < n; i++)
        if (v[i] > best) best = v[i];
    cout << best << endl;
}
'''
cp02f = cp02.replace("    vector<int> v(n);", "    if (n == 0) { cout << \"NONE\" << endl; return 0; }\n    vector<int> v(n);")
add("CP02", 1, "OTHER_ERROR", "Never handles n = 0, so it prints -1000000 instead of NONE.", cp02, cp02f)
add("CP02", 2, "CORRECT", "passes", cp02f)

cp03 = r'''
#include <iostream>
using namespace std;

int twice(int x) {
    return x * 2;
}

int main() {
    int x;
    cout << "Enter x: ";
    cin >> x;
    cout << twice(x) + 1 << endl;
    return 0;
}
'''
cp03f = cp03.replace('    cout << "Enter x: ";\n', "")
add("CP03", 1, "OTHER_ERROR", "Prints an extra 'Enter x: ' prompt before the answer.", cp03, cp03f)
add("CP03", 2, "CORRECT", "passes", cp03f)

cp09 = r'''
#include <cstdio>
int main(){
    int n;
    scanf("%d",&n);
    int s=0;
    for(int i=0;i<n;i++) s+=i*i;
    printf("%d\n",s);
    return 0;
}
'''
cp09f = cp09.replace("int s=0;", "long long s=0;").replace("s+=i*i;", "s+=(long long)i*i;").replace('printf("%d\\n",s);', 'printf("%lld\\n",s);')
add("CP09", 1, "CPP_INT_OVERFLOW", "The running sum and i*i are int, so large n overflows.", cp09, cp09f)

cp08 = r'''
#include <bits/stdc++.h>
using namespace std;
int main(){
    int n; cin >> n;
    vector<int> a(n);
    for(auto &x : a) cin >> x;
    int t; cin >> t;
    for(int i = 0; i < n; i++){
        if(a[i] == t){
            cout << i << endl;
            return 0;
        }
    }
    cout << "Not Found" << endl;
}
'''
cp08f = cp08.replace('"Not Found"', '"NOT FOUND"')
add("CP08", 1, "OTHER_ERROR", "Prints 'Not Found' instead of the required 'NOT FOUND'.", cp08, cp08f)
add("CP09", 2, "CORRECT", "passes", cp09f)
add("CP08", 2, "CORRECT", "passes", cp08f)

cp13a = r'''
#include <bits/stdc++.h>
using namespace std;
int main(){
    ios::sync_with_stdio(false); cin.tie(nullptr);
    int n; cin >> n;
    vector<long long> a(n);
    for (int i=0;i<n;i++) cin >> a[i];
    if (n < 2) { cout << "NONE\n"; return 0; }
    sort(a.begin(), a.end());
    cout << a[n-2] << "\n";
}
'''
cp13ok = r'''
#include <bits/stdc++.h>
using namespace std;
int main(){
    ios::sync_with_stdio(false); cin.tie(nullptr);
    int n; cin >> n;
    vector<long long> a(n);
    for (int i=0;i<n;i++) cin >> a[i];
    sort(a.begin(), a.end());
    a.erase(unique(a.begin(), a.end()), a.end());
    if (a.size() < 2) { cout << "NONE\n"; return 0; }
    cout << a[a.size()-2] << "\n";
}
'''
cp13a_f = cp13a.replace('    cout << a[n-2] << "\\n";',
    '    a.erase(unique(a.begin(), a.end()), a.end());\n    if (a.size() < 2) { cout << "NONE\\n"; return 0; }\n    cout << a[a.size()-2] << "\\n";')
add("CP13", 1, "OTHER_ERROR", "Ignores the distinct requirement and prints the second element of the sorted list, so duplicates of the maximum break it.", cp13a, cp13a_f)
cp13b = cp13ok.replace("a[a.size()-2]", "a[a.size()-1]")
add("CP13", 2, "CPP_OFF_BY_ONE", "Indexes a.size()-1 after dedup, which is the largest value, not the second largest.", cp13b, cp13ok)
add("CP13", 3, "CORRECT", "passes", cp13ok)

cp16 = r'''
#include <iostream>
#include <vector>
#include <algorithm>
using namespace std;
int main() {
    int n;
    cin >> n;
    vector<int> nums(n);
    for (int i = 0; i < n; i++) {
        cin >> nums[i];
    }
    cout << nums[n / 2] << endl;
    return 0;
}
'''
cp16f = cp16.replace("    cout << nums[n / 2]", "    sort(nums.begin(), nums.end());\n    cout << nums[n / 2]")
add("CP16", 1, "OTHER_ERROR", "Takes the middle element without sorting the values first.", cp16, cp16f)
add("CP16", 2, "CORRECT", "passes", cp16f)

cp20 = r'''
#include <iostream>
using namespace std;

int gcd(int a, int b) {
    while (b != 0) {
        int r = a % b;
        a = b;
        b = r;
    }
    cout << a << endl;
    return 0;
}

int main() {
    int a, b;
    cin >> a >> b;
    cout << gcd(a, b) + 1 << endl;
    return 0;
}
'''
cp20f = cp20.replace("    cout << a << endl;\n    return 0;\n}", "    return a;\n}", 1)
add("CP20", 1, "M03_MISSING_RETURN", "gcd prints its result and returns 0, so main prints the gcd and then 1.", cp20, cp20f)
add("CP20", 2, "CORRECT", "passes", cp20f)

cp25 = r'''
#include <iostream>
using namespace std;
int main(){
    int score;
    cin >> score;
    if (score > 90 && score <= 100) cout << "A" << endl;
    else if (score >= 80 && score <= 89) cout << "B" << endl;
    else if (score >= 70 && score <= 79) cout << "C" << endl;
    else if (score >= 60 && score <= 69) cout << "D" << endl;
    else if (score >= 0 && score <= 59) cout << "F" << endl;
    else cout << "INVALID" << endl;
    return 0;
}
'''
cp25ok = cp25.replace("score > 90", "score >= 90")
add("CP25", 1, "CPP_RANGE_CHECK", "Uses score > 90 for A, so a score of exactly 90 falls through to INVALID.", cp25, cp25ok)
cp25b = r'''
#include <iostream>
using namespace std;

int main() {
    int s;
    cin >> s;
    if (s < 0 || s > 100) {
        cout << "Invalid" << endl;
    } else if (s >= 90 && s <= 100) {
        cout << "A" << endl;
    } else if (s >= 80 && s <= 89) {
        cout << "B" << endl;
    } else if (s >= 70 && s <= 79) {
        cout << "C" << endl;
    } else if (s >= 60 && s <= 69) {
        cout << "D" << endl;
    } else {
        cout << "F" << endl;
    }
    return 0;
}
'''
cp25bf = cp25b.replace('"Invalid"', '"INVALID"')
add("CP25", 2, "OTHER_ERROR", "Prints 'Invalid' instead of 'INVALID' for out-of-range scores.", cp25b, cp25bf)
add("CP25", 3, "CORRECT", "passes", cp25bf)

cp28 = r'''
#include <cstdio>

int main() {
    int age;
    scanf("%d", &age);
    int price;
    if (age < 0) price = -1;
    else if (age >= 0 && age <= 5) price = 0;
    else if (age >= 6 && age <= 17) price = 7;
    else if (age >= 18 && age <= 64) price = 12;
    else price = 10;
    printf("%d\n", price);
    return 0;
}
'''
cp28f = cp28.replace("else price = 10;", "else price = 8;")
add("CP28", 1, "OTHER_ERROR", "Charges 10 for ages 65 and over instead of 8.", cp28, cp28f)
add("CP28", 2, "CORRECT", "passes", cp28f)

cp21 = r'''
#include <bits/stdc++.h>
using namespace std;
int main(){
    int n; scanf("%d",&n);
    vector<int> v(n);
    for(int i=0;i<n;i++) scanf("%d",&v[i]);
    // last one goes first
    printf("%d", v[n-1]);
    for(int i=0;i<=n-1;i++) printf(" %d", v[i]);
    printf("\n");
    return 0;
}
'''
cp21ok = cp21.replace("i<=n-1;", "i<n-1;")
add("CP21", 1, "CPP_LOOP_BOUNDARY", "The second loop uses <= n-1, so the last value is printed again at the end.", cp21, cp21ok)
cp21b = cp21ok.replace('    printf("%d", v[n-1]);\n    for(int i=0;i<n-1;i++) printf(" %d", v[i]);\n    printf("\\n");',
                       '    printf("%d\\n", v[n-1]);\n    for(int i=0;i<n-1;i++) printf("%d\\n", v[i]);')
assert cp21b != cp21ok
add("CP21", 2, "OTHER_ERROR", "Prints each value on its own line instead of all on one line separated by spaces.", cp21b, cp21ok)
add("CP21", 3, "CORRECT", "passes", cp21ok)

for a in A:
    if a["fixed_code"] is not None:
        assert a["fixed_code"] != a["code"], a["seq"]
json.dump({"student": "noor", "attempts": A}, open(OUT, "w", encoding="utf8"), indent=1)
print(len(A))
