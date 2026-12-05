import json, os
A = []
def add(problem, attempt, label, note, code, fixed=None):
    A.append({"seq": len(A)+1, "problem": problem, "attempt": attempt, "label": label,
              "note": note, "code": code.lstrip("\n"), "fixed_code": fixed.lstrip("\n") if fixed else None})

# 1 CP01
c = r'''
#include <bits/stdc++.h>
using namespace std;
int main(){
    int n;
    cin>>n;
    int sum=0;
    for(int i=0;i<=n;i++) sum+=i;
    cout<<sum<<endl;
}
'''
add("CP01",1,"CPP_LOOP_BOUNDARY","The loop uses i<=n so it also adds n, but the bound is exclusive.",c,c.replace("i<=n","i<n"))
# 2
c = r'''
#include <bits/stdc++.h>
using namespace std;
int main(){
    int n;
    cin>>n;
    int sum=0;
    for(int i=0;i<n;i++) sum+=i;
    cout<<sum<<endl;
}
'''
add("CP01",2,"CORRECT","passes",c)
# 3 CP09
c = r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    int sum = 0;
    for (int i = 0; i < n; i++) {
        sum += i * i;
    }
    cout << sum << "\n";
    return 0;
}
'''
f = c.replace("int sum = 0;","long long sum = 0;").replace("for (int i = 0;","for (long long i = 0;")
add("CP09",1,"CPP_INT_OVERFLOW","sum and i*i are int, so for large n (up to 100000) the sum of squares overflows.",c,f)
# 4
c = r'''
#include <iostream>
using namespace std;

int main() {
    long long n;
    cin >> n;
    long long sum = 0;
    for (long long i = 0; i < n; i++) {
        sum += i * i;
    }
    cout << sum << "\n";
    return 0;
}
'''
add("CP09",2,"CORRECT","passes",c)
# 5 CP10
c = r'''
#include <cstdio>
int main(){
    int n,k;
    scanf("%d %d",&n,&k);
    int cnt=0;
    for(int i=1;i<n;i++){
        if(i%k==0) cnt++;
    }
    printf("%d\n",cnt);
    return 0;
}
'''
add("CP10",1,"CPP_OFF_BY_ONE","The counter loop starts at 1, so the multiple 0 is never counted.",c,c.replace("int i=1;","int i=0;"))
# 6
c = r'''
#include <cstdio>
int main(){
    int n,k;
    scanf("%d %d",&n,&k);
    int cnt=0;
    for(int i=0;i<=n;i++){
        if(i%k==0) cnt++;
    }
    printf("%d\n",cnt);
    return 0;
}
'''
add("CP10",2,"CPP_LOOP_BOUNDARY","The loop runs with i<=n so n itself is checked even though the range stops at n-1.",c,c.replace("i<=n","i<n"))
# 7
c = r'''
#include <cstdio>
int main(){
    int n,k;
    scanf("%d %d",&n,&k);
    int cnt=0;
    for(int i=0;i<n;i++){
        if(i%k==0) cnt++;
    }
    printf("%d\n",cnt);
    return 0;
}
'''
add("CP10",3,"CORRECT","passes",c)
# 8 CP11
c = r'''
#include <bits/stdc++.h>
using namespace std;

int main(){
    int n; cin >> n;
    // print backwards
    for (int i = n; i >= 0; i--)
        cout << i << "\n";
}
'''
add("CP11",1,"CPP_OFF_BY_ONE","The loop starts at n instead of n-1, so it prints one extra number at the top.",c,c.replace("int i = n;","int i = n - 1;"))
# 9
c = r'''
#include <bits/stdc++.h>
using namespace std;

int main(){
    int n; cin >> n;
    // print backwards
    for (int i = n - 1; i > 0; i--)
        cout << i << "\n";
}
'''
add("CP11",2,"CPP_LOOP_BOUNDARY","The test i > 0 stops before printing 0.",c,c.replace("i > 0;","i >= 0;"))
# 10
c = r'''
#include <bits/stdc++.h>
using namespace std;

int main(){
    int n; cin >> n;
    // print backwards
    for (int i = n - 1; i >= 0; i--)
        cout << i << "\n";
}
'''
add("CP11",3,"CORRECT","passes",c)
# 11 CP04
c = r'''
#include <iostream>
#include <vector>
using namespace std;
int main(){
    int n;
    cin>>n;
    if(n==0){
        cout<<"EMPTY"<<endl;
        return 0;
    }
    vector<int> v(n);
    for(int i=0;i<n;i++) cin>>v[i];
    cout<<v[n]<<endl;
    return 0;
}
'''
add("CP04",1,"CPP_OFF_BY_ONE","Prints v[n], one past the last element, instead of v[n-1].",c,c.replace("v[n]<<","v[n-1]<<"))
# 12
c = r'''
#include <iostream>
#include <vector>
using namespace std;
int main(){
    int n;
    cin>>n;
    if(n==0){
        cout<<"Empty"<<endl;
        return 0;
    }
    vector<int> v(n);
    for(int i=0;i<n;i++) cin>>v[i];
    cout<<v[n-1]<<endl;
    return 0;
}
'''
add("CP04",2,"OTHER_ERROR","Prints Empty instead of the required EMPTY when n is 0.",c,c.replace('"Empty"','"EMPTY"'))
# 13
c = r'''
#include <iostream>
#include <vector>
using namespace std;
int main(){
    int n;
    cin>>n;
    if(n==0){
        cout<<"EMPTY"<<endl;
        return 0;
    }
    vector<int> v(n);
    for(int i=0;i<n;i++) cin>>v[i];
    cout<<v[n-1]<<endl;
    return 0;
}
'''
add("CP04",3,"CORRECT","passes",c)
# 14 CP08
c = r'''
#include <bits/stdc++.h>
using namespace std;
int main(){
    int n; cin>>n;
    vector<int> a(n);
    for(auto &x:a) cin>>x;
    int t; cin>>t;
    for(int i=0;i<n;i++){
        if(a[i]==t){
            cout<<a[i]<<endl;
            return 0;
        }
    }
    cout<<"NOT FOUND"<<endl;
}
'''
add("CP08",1,"M02_INDEX_VALUE","Prints the matching value a[i] instead of its position i.",c,c.replace("cout<<a[i]<<endl;","cout<<i<<endl;"))
# 15
c = r'''
#include <bits/stdc++.h>
using namespace std;
int main(){
    int n; cin>>n;
    vector<int> a(n);
    for(auto &x:a) cin>>x;
    int t; cin>>t;
    int pos=-1;
    for(int i=0;i<n;i++){
        if(a[i]==t){
            pos=i;
        }
    }
    if(pos==-1) cout<<"NOT FOUND"<<endl;
    else cout<<pos<<endl;
}
'''
add("CP08",2,"OTHER_ERROR","Without a break the loop keeps going and reports the last match instead of the first.",c,c.replace("pos=i;\n","pos=i;\n            break;\n"))
# 16 CP21
c = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> a(n);
    for (int i = 0; i < n; i++) cin >> a[i];
    cout << a[n - 1];
    for (int i = 0; i <= n - 1; i++) {
        cout << " " << a[i];
    }
    cout << endl;
    return 0;
}
'''
add("CP21",1,"CPP_LOOP_BOUNDARY","The loop uses <= n-1 so it prints the last value again at the end.",c,c.replace("i <= n - 1;","i < n - 1;"))
# 17 CP22
c = r'''
#include <bits/stdc++.h>
using namespace std;
int main(){
    int n,k;
    cin>>n;
    vector<long long> a(n);
    for(int i=0;i<n;i++) cin>>a[i];
    cin>>k;
    long long s=0;
    for(int i=n-k+1;i<n;i++) s+=a[i];
    cout<<s<<"\n";
}
'''
add("CP22",1,"CPP_OFF_BY_ONE","The loop starts at n-k+1 so it sums only the last k-1 values.",c,c.replace("int i=n-k+1;","int i=n-k;"))
# 18
c = r'''
#include <bits/stdc++.h>
using namespace std;
int main(){
    int n,k;
    cin>>n;
    vector<long long> a(n);
    for(int i=0;i<n;i++) cin>>a[i];
    cin>>k;
    long long s=0;
    for(int i=0;i<k;i++) s+=a[i];
    cout<<s<<"\n";
}
'''
add("CP22",2,"OTHER_ERROR","Sums the first k values instead of the last k values.",c,c.replace("for(int i=0;i<k;i++)","for(int i=n-k;i<n;i++)"))
# 19 CP05
c = r'''
#include <iostream>
using namespace std;
int main()
{
    int x;
    cin >> x;
    if (x > 1 && x <= 10)
        cout << "IN" << endl;
    else
        cout << "OUT" << endl;
    return 0;
}
'''
add("CP05",1,"CPP_RANGE_CHECK","Uses x > 1, so x = 1 is wrongly reported OUT although the range is closed.",c,c.replace("x > 1 &&","x >= 1 &&"))
# 20 CP06
c = r'''
#include <cstdio>
int main() {
    int x;
    scanf("%d", &x);
    if (x = 0) printf("ZERO\n");
    else printf("NONZERO\n");
    return 0;
}
'''
add("CP06",1,"CPP_ASSIGN_VS_COMPARE","The condition x = 0 assigns instead of comparing, so ZERO is never printed.",c,c.replace("if (x = 0)","if (x == 0)"))
# 21 CP02
c = r'''
#include <bits/stdc++.h>
using namespace std;
int main(){
    int n;
    cin>>n;
    if(n==0){ cout<<"NONE\n"; return 0; }
    int best;
    for(int i=0;i<n;i++){
        int x; cin>>x;
        if(x>best) best=x;
    }
    cout<<best<<"\n";
}
'''
add("CP02",1,"CPP_UNINITIALIZED_VAR","best is compared before it is ever given a value.",c,c.replace("int best;","int best=INT_MIN;"))
# 22
c = r'''
#include <bits/stdc++.h>
using namespace std;
int main(){
    int n;
    cin>>n;
    if(n==0){ cout<<"NONE\n"; return 0; }
    int best=0;
    for(int i=0;i<n;i++){
        int x; cin>>x;
        if(x>best) best=x;
    }
    cout<<best<<"\n";
}
'''
add("CP02",2,"OTHER_ERROR","Starting best at 0 gives the wrong answer when every value is negative.",c,c.replace("int best=0;","int best=INT_MIN;"))
# 23 CP14
c = r'''
#include <iostream>
#include <vector>
#include <algorithm>
using namespace std;

int main(){
    int n,k;
    cin>>n;
    vector<int> v(n);
    for(int i=0;i<n;i++) cin>>v[i];
    cin>>k;
    sort(v.begin(),v.end());
    cout<<v[k]<<endl;
}
'''
add("CP14",1,"CPP_OFF_BY_ONE","k counts from 1 but is used directly as a 0-based index; it should be v[k-1].",c,c.replace("v[k]","v[k-1]"))
# 24
c = r'''
#include <iostream>
#include <vector>
#include <algorithm>
using namespace std;

int main(){
    int n,k;
    cin>>n;
    vector<int> v(n);
    for(int i=0;i<n;i++) cin>>v[i];
    cin>>k;
    sort(v.begin(),v.end());
    cout<<v[k-1]<<endl;
}
'''
add("CP14",2,"CORRECT","passes",c)
# 25 CP20
c = r'''
#include <bits/stdc++.h>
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
add("CP20",1,"OTHER_ERROR","Prints gcd(a, b) but forgets to add 1 as the task asks.",c,c.replace("cout << gcd(a, b) << endl;","cout << gcd(a, b) + 1 << endl;"))

for a in A:
    if a["fixed_code"] is not None:
        assert a["fixed_code"] != a["code"], a["seq"]
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "student_omar.json")
json.dump({"student":"omar","attempts":A}, open(out,"w",encoding="utf8"), indent=1)
print(len(A))
