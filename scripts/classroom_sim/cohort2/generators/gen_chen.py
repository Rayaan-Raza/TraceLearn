import json, sys
A = []
def add(problem, label, note, code, fixed=None):
    att = sum(1 for a in A if a["problem"] == problem) + 1
    A.append({"seq": len(A) + 1, "problem": problem, "attempt": att, "label": label,
              "note": note, "code": code.lstrip("\n"), "fixed_code": fixed.lstrip("\n") if fixed else None})

# 1 CP01 OTHER: python-style labelled print
cp01_bad = r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    int total_sum = 0;
    // like for i in range(n)
    for (int i = 0; i < n; i++) {
        total_sum += i;
    }
    cout << "The sum is " << total_sum << endl;
    return 0;
}
'''
cp01_ok = cp01_bad.replace('cout << "The sum is " << total_sum << endl;', 'cout << total_sum << endl;')
add("CP01", "OTHER_ERROR", "printed it like print(\"The sum is\", total), the checker only wants the number", cp01_bad, cp01_ok)
# 2
add("CP01", "CORRECT", "passes", cp01_ok)

# 3 CP02 UNINIT
cp02_bad = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int how_many;
    cin >> how_many;
    if (how_many == 0) {
        cout << "NONE" << endl;
        return 0;
    }
    vector<int> numbers(how_many);
    for (int i = 0; i < how_many; i++) {
        cin >> numbers[i];
    }
    int largest_value;
    for (int number : numbers) {
        if (number > largest_value) {
            largest_value = number;
        }
    }
    cout << largest_value << endl;
    return 0;
}
'''
cp02_fix = cp02_bad.replace("int largest_value;", "int largest_value = numbers[0];")
add("CP02", "CPP_UNINITIALIZED_VAR", "declared largest_value without giving it a start value, all-negative list prints 0", cp02_bad, cp02_fix)

# 4 CP03 M03
cp03_bad = r'''
#include <iostream>
using namespace std;

void twice(int x) {
    cout << x * 2 << endl;
}

int main() {
    int x;
    cin >> x;
    twice(x);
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
add("CP03", "M03_MISSING_RETURN", "twice printed the doubled number instead of handing it back, so main never added 1", cp03_bad, cp03_fix)
# 5
add("CP03", "CORRECT", "passes", cp03_fix)

# 6 CP05 RANGE_CHECK
cp05_bad = r'''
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
cp05_fix = cp05_bad.replace("if (1 <= x <= 10)", "if (1 <= x && x <= 10)")
add("CP05", "CPP_RANGE_CHECK", "wrote 1 <= x <= 10 like in Python, 0 came out IN", cp05_bad, cp05_fix)
# 7
add("CP05", "CORRECT", "passes", cp05_fix)

# 8 CP07 OVERFLOW
cp07_bad = r'''
#include <iostream>
using namespace std;

int factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}

int main() {
    int n;
    cin >> n;
    cout << factorial(n) << endl;
    return 0;
}
'''
cp07_fix = cp07_bad.replace("int factorial(int n) {", "long long factorial(int n) {")
add("CP07", "CPP_INT_OVERFLOW", "used int for the factorial, fine for 5 but big n like 15 gives a nonsense number", cp07_bad, cp07_fix)

# 9 CP08 M02
cp08_bad = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> numbers(n);
    for (int i = 0; i < n; i++) cin >> numbers[i];
    int target;
    cin >> target;

    for (int i = 0; i < n; i++) {
        if (numbers[i] == target) {
            cout << numbers[i] << endl;
            return 0;
        }
    }
    cout << "NOT FOUND" << endl;
    return 0;
}
'''
cp08_fix = cp08_bad.replace("cout << numbers[i] << endl;", "cout << i << endl;")
add("CP08", "M02_INDEX_VALUE", "printed the number I found instead of where it was, got 30 not 2", cp08_bad, cp08_fix)

# 10 CP09 OVERFLOW
cp09_bad = r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    int sum_of_squares = 0;
    for (int i = 0; i < n; i++) {
        sum_of_squares += i * i;
    }
    cout << sum_of_squares << endl;
    return 0;
}
'''
cp09_fix = cp09_bad.replace("int sum_of_squares = 0;", "long long sum_of_squares = 0;").replace("for (int i = 0; i < n; i++)", "for (long long i = 0; i < n; i++)")
add("CP09", "CPP_INT_OVERFLOW", "sum in an int, passes the small ones but n = 100000 comes out negative", cp09_bad, cp09_fix)
# 11
add("CP09", "CORRECT", "passes", cp09_fix)

# 12 CP11 WRONG_LOOP_DIR
cp11_bad = r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    for (int number = 0; number < n; number++) {
        cout << number << endl;
    }
    return 0;
}
'''
cp11_fix = cp11_bad.replace("for (int number = 0; number < n; number++)", "for (int number = n - 1; number >= 0; number--)")
add("CP11", "CPP_WRONG_LOOP_DIR", "looped 0 up to n-1 like range(n), it has to count down", cp11_bad, cp11_fix)
# 13
add("CP11", "CORRECT", "passes", cp11_fix)

# 14 CP13 OTHER: ignored distinct
cp13_bad = r'''
#include <iostream>
#include <vector>
#include <algorithm>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> values(n);
    for (int i = 0; i < n; i++) {
        cin >> values[i];
    }
    sort(values.begin(), values.end());
    reverse(values.begin(), values.end());
    if (values.size() < 2) {
        cout << "NONE" << endl;
    } else {
        cout << values[1] << endl;
    }
    return 0;
}
'''
cp13_fix = cp13_bad.replace("    reverse(values.begin(), values.end());\n",
    "    values.erase(unique(values.begin(), values.end()), values.end());\n    reverse(values.begin(), values.end());\n")
add("CP13", "OTHER_ERROR", "forgot duplicates count once, 4 4 4 1 printed 4", cp13_bad, cp13_fix)

# 15 CP16 ARRAY_BOUNDS
cp16_bad = r'''
#include <iostream>
#include <algorithm>
using namespace std;

int main() {
    int n;
    cin >> n;
    int numbers[1000];
    for (int i = 0; i < n; i++) {
        cin >> numbers[i];
    }
    sort(numbers, numbers + n);
    int middle_index = n / 2;
    cout << numbers[middle_index] << endl;
    return 0;
}
'''
cp16_fix = cp16_bad.replace("int numbers[1000];", "int numbers[100000];")
add("CP16", "CPP_ARRAY_BOUNDS", "made the array 1000 long thinking that's plenty, n can be 100000 and it crashes", cp16_bad, cp16_fix)

# 16 CP18 M03
cp18_bad = r'''
#include <iostream>
using namespace std;

void largest_of_three(int a, int b, int c) {
    int biggest = a;
    if (b > biggest) {
        biggest = b;
    }
    if (c > biggest) {
        biggest = c;
    }
    cout << biggest << endl;
}

int main() {
    int a, b, c;
    cin >> a >> b >> c;
    largest_of_three(a, b, c);
    return 0;
}
'''
cp18_fix = r'''
#include <iostream>
using namespace std;

int largest_of_three(int a, int b, int c) {
    int biggest = a;
    if (b > biggest) {
        biggest = b;
    }
    if (c > biggest) {
        biggest = c;
    }
    return biggest;
}

int main() {
    int a, b, c;
    cin >> a >> b >> c;
    cout << largest_of_three(a, b, c) + 1 << endl;
    return 0;
}
'''
add("CP18", "M03_MISSING_RETURN", "function shows the biggest one instead of giving it back, so no +1, printed 9 not 10", cp18_bad, cp18_fix)

# 17 CP19 OTHER: python modulo
cp19_bad = r'''
#include <iostream>
using namespace std;

bool is_even(int x) {
    if (x % 2 == 1) {
        return false;
    }
    return true;
}

int main() {
    int x;
    cin >> x;
    if (is_even(x)) {
        cout << 1 << endl;
    } else {
        cout << 0 << endl;
    }
    return 0;
}
'''
cp19_fix = cp19_bad.replace("if (x % 2 == 1) {", "if (x % 2 != 0) {")
add("CP19", "OTHER_ERROR", "checked x % 2 == 1 like in Python, but -7 % 2 is -1 in C++ so -7 counted as even", cp19_bad, cp19_fix)

# 18 CP20 CORRECT
cp20_ok = r'''
#include <iostream>
using namespace std;

int gcd(int a, int b) {
    // euclid: keep going until the remainder is 0
    while (b != 0) {
        int remainder = a % b;
        a = b;
        b = remainder;
    }
    return a;
}

int main() {
    int first_number, second_number;
    cin >> first_number >> second_number;
    cout << gcd(first_number, second_number) + 1 << endl;
    return 0;
}
'''
add("CP20", "CORRECT", "passes", cp20_ok)

# 19 CP25 RANGE_CHECK
cp25_bad = r'''
#include <iostream>
#include <string>
using namespace std;

int main() {
    int score;
    cin >> score;
    string grade;
    if (0 <= score <= 100) {
        if (score >= 90 && score <= 100) grade = "A";
        else if (score >= 80 && score <= 89) grade = "B";
        else if (score >= 70 && score <= 79) grade = "C";
        else if (score >= 60 && score <= 69) grade = "D";
        else grade = "F";
    } else {
        grade = "INVALID";
    }
    cout << grade << endl;
    return 0;
}
'''
cp25_fix = cp25_bad.replace("if (0 <= score <= 100) {", "if (0 <= score && score <= 100) {")
add("CP25", "CPP_RANGE_CHECK", "wrote 0 <= score <= 100 for the valid check again, 105 got F instead of INVALID", cp25_bad, cp25_fix)

# 20 CP30 OTHER: cin >> word
cp30_bad = r'''
#include <iostream>
#include <string>
using namespace std;

int main() {
    string password;
    cin >> password;
    if (password.length() >= 8) {
        cout << "OK" << endl;
    } else {
        cout << "TOO SHORT" << endl;
    }
    return 0;
}
'''
cp30_fix = cp30_bad.replace("cin >> password;", "getline(cin, password);")
add("CP30", "OTHER_ERROR", "thought cin >> reads the whole line like input(), it stops at the first space", cp30_bad, cp30_fix)

# 21 CP32 OTHER: forgot capitals
cp32_bad = r'''
#include <iostream>
#include <string>
using namespace std;

int main() {
    string line;
    getline(cin, line);
    char first_char = line[0];
    if (first_char == 'a' || first_char == 'e' || first_char == 'i' || first_char == 'o' || first_char == 'u') {
        cout << "VOWEL" << endl;
    } else {
        cout << "CONSONANT" << endl;
    }
    return 0;
}
'''
cp32_fix = cp32_bad.replace("first_char == 'u') {",
    "first_char == 'u' ||\n        first_char == 'A' || first_char == 'E' || first_char == 'I' || first_char == 'O' || first_char == 'U') {")
add("CP32", "OTHER_ERROR", "only checked the small vowels, E came out CONSONANT", cp32_bad, cp32_fix)

# 22 CP34 OVERFLOW
cp34_bad = r'''
#include <iostream>
using namespace std;

int power(int base, int exponent) {
    if (exponent == 0) {
        return 1;
    }
    return base * power(base, exponent - 1);
}

int main() {
    int base, exponent;
    cin >> base >> exponent;
    cout << power(base, exponent) << endl;
    return 0;
}
'''
cp34_fix = cp34_bad.replace("int power(int base, int exponent) {", "long long power(int base, int exponent) {")
add("CP34", "CPP_INT_OVERFLOW", "power returns int, 2^10 is fine but 10^18 doesn't fit", cp34_bad, cp34_fix)

# 23 CP37 WRONG_LOOP_DIR
cp37_bad = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> values(n);
    for (int i = 0; i < n; i++) {
        cin >> values[i];
    }
    int target;
    cin >> target;

    int last_position = -1;
    for (int i = 0; i < n; i++) {
        if (values[i] == target) {
            last_position = i;
            break;
        }
    }
    if (last_position == -1) {
        cout << "NOT FOUND" << endl;
    } else {
        cout << last_position << endl;
    }
    return 0;
}
'''
cp37_fix = cp37_bad.replace("    for (int i = 0; i < n; i++) {\n        if (values[i] == target)",
                            "    for (int i = n - 1; i >= 0; i--) {\n        if (values[i] == target)")
add("CP37", "CPP_WRONG_LOOP_DIR", "scanned from the front and stopped at the first match, got 1 instead of 3", cp37_bad, cp37_fix)

# 24 CP39 M02
cp39_bad = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> values(n);
    for (int i = 0; i < n; i++) {
        cin >> values[i];
    }
    for (int i = 0; i < n; i++) {
        if (values[i] < 0) {
            cout << values[i] << endl;
            return 0;
        }
    }
    cout << "NONE" << endl;
    return 0;
}
'''
cp39_fix = cp39_bad.replace("cout << values[i] << endl;", "cout << i << endl;")
add("CP39", "M02_INDEX_VALUE", "printed the negative number itself, it wanted the position", cp39_bad, cp39_fix)

# 25 CP40 CORRECT with long long sum
cp40_ok = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<long long> sorted_values(n);
    for (int i = 0; i < n; i++) {
        cin >> sorted_values[i];
    }
    long long target;
    cin >> target;

    // values can be big so the sum is long long
    long long sum_before = 0;
    int index = 0;
    while (index < n && sorted_values[index] < target) {
        sum_before += sorted_values[index];
        index++;
    }
    cout << index << " " << sum_before << endl;
    return 0;
}
'''
add("CP40", "CORRECT", "passes", cp40_ok)

assert len(A) == 25
json.dump({"student": "chen", "attempts": A}, open(sys.argv[1], "w", encoding="utf8"), indent=1)
from collections import Counter
print(Counter(a["label"] for a in A))
