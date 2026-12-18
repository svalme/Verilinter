// breadth: reports | A relational comparison between a signed and an unsigned operand of the same width evaluates as unsigned.
// pair: relational-operand-signedness
module top(input wire signed [3:0] sa, input wire [3:0] ua, output wire o);
  assign o = sa < ua;
endmodule

// breadth: clean | A relational comparison where both operands are signed.
// pair: relational-operand-signedness
module top(input wire signed [3:0] sa, input wire signed [3:0] sb, output wire o);
  assign o = sa < sb;
endmodule

// breadth: clean | A relational comparison where both operands are unsigned.
module top(input wire [3:0] ua, input wire [3:0] ub, output wire o);
  assign o = ua < ub;
endmodule

// breadth: reports | All four relational operators report when mixing signed and unsigned operands.
// expect: 4
module top(input wire signed [3:0] sa, input wire [3:0] ua, output wire [3:0] o);
  assign o[0] = sa < ua;
  assign o[1] = sa <= ua;
  assign o[2] = sa > ua;
  assign o[3] = sa >= ua;
endmodule

// breadth: reports | An equality comparison between a signed and an unsigned operand of different widths converts the signed operand to unsigned, so it is zero-extended and loses its sign extension.
// pair: equality-width-dependence
module top(input wire signed [3:0] sa, input wire [7:0] ub, output wire o);
  assign o = sa == ub;
endmodule

// breadth: clean | An equality comparison between a signed and an unsigned operand of equal width compares identical bit patterns.
// pair: equality-width-dependence
module top(input wire signed [3:0] sa, input wire [3:0] ua, output wire o);
  assign o = sa == ua;
endmodule

// breadth: clean | An equality comparison between two signed operands of different widths sign-extends the narrower one.
module top(input wire signed [3:0] sa, input wire signed [7:0] sb, output wire o);
  assign o = sa == sb;
endmodule

// breadth: reports | All six equality, case-equality, and wildcard-equality operators report when signedness and width both differ.
// expect: 6
module top(input wire signed [3:0] sa, input wire [7:0] ub, output wire [5:0] o);
  assign o[0] = sa == ub;
  assign o[1] = sa != ub;
  assign o[2] = sa === ub;
  assign o[3] = sa !== ub;
  assign o[4] = sa ==? ub;
  assign o[5] = sa !=? ub;
endmodule

// breadth: reports | A 32-bit signed integer variable compared relationally with a 32-bit unsigned vector mixes signedness at equal width.
// pair: integer-relational-versus-equality-at-32-bits
module top(input wire [31:0] ua, output wire o);
  integer k;
  assign o = ua < k;
endmodule

// breadth: clean | A 32-bit signed integer variable compared for equality with a 32-bit unsigned vector has equal width, so bit patterns compare the same.
// pair: integer-relational-versus-equality-at-32-bits
module top(input wire [31:0] ua, output wire o);
  integer k;
  assign o = ua == k;
endmodule

// breadth: reports | A 32-bit signed integer variable compared for equality with a narrower unsigned vector differs in both signedness and width.
module top(input wire [3:0] ua, output wire o);
  integer k;
  assign o = ua == k;
endmodule

// breadth: clean | Casting the unsigned operand with $signed makes both operands signed.
// pair: explicit-signedness-cast
module top(input wire signed [3:0] sa, input wire [3:0] ua, output wire o);
  assign o = sa < $signed(ua);
endmodule

// breadth: reports | Without the $signed cast on the unsigned operand, the relational comparison mixes signedness.
// pair: explicit-signedness-cast
module top(input wire signed [3:0] sa, input wire [3:0] ua, output wire o);
  assign o = sa < ua;
endmodule

// breadth: clean | Casting the signed operand with $unsigned makes both operands unsigned.
module top(input wire signed [3:0] sa, input wire [3:0] ua, output wire o);
  assign o = $unsigned(sa) < ua;
endmodule

// breadth: clean | A non-negative unsized decimal literal has the same value read as signed or unsigned and is skipped.
module top(input wire [3:0] ua, input wire signed [3:0] sa, output wire o, p);
  assign o = ua < 5;
  assign p = sa < 5;
endmodule

// breadth: clean | A negative unsized literal compared with an unsigned operand is out of the unsigned operand's range and is reported by COMPARISON_WIDTH_MISMATCH on purpose.
// pair: negative-literal-form
module top(input wire [3:0] ua, output wire o);
  assign o = ua < -1;
endmodule

// breadth: clean | A localparam with a non-negative value is fixed and reads the same signed or unsigned, so comparing it with an unsigned vector is not a mismatch.
// pair: constant-symbol-versus-variable
module top(input wire [3:0] ua, output wire o);
  localparam int P = 3;
  assign o = ua < P;
endmodule

// breadth: reports | A signed `int` variable is a runtime variable and is reported when compared with an unsigned vector.
// pair: constant-symbol-versus-variable
module top(input wire [3:0] ua, output wire o);
  int v;
  assign o = ua < v;
endmodule

// breadth: clean | An enum member with a non-negative value is fixed and reads the same signed or unsigned, so comparing it with an unsigned vector is not a mismatch.
module top(input wire [3:0] ua, output wire o);
  typedef enum int {IDLE = 0, RUN = 1} st_e;
  assign o = ua < IDLE;
endmodule

// breadth: reports | A concatenation is always unsigned by IEEE 1800, even when all of its members are signed.
// pair: concatenation-is-unsigned
module top(input wire signed [3:0] sa, sb, input wire signed [7:0] sc, output wire o);
  assign o = {sa, sb} < sc;
endmodule

// breadth: clean | Comparing that concatenation against an unsigned vector matches signedness.
// pair: concatenation-is-unsigned
module top(input wire signed [3:0] sa, sb, input wire [7:0] uc, output wire o);
  assign o = {sa, sb} < uc;
endmodule

// breadth: reports | A sum of two signed operands is signed, so comparing it with an unsigned operand mixes signedness.
// pair: arithmetic-operand-signedness
module top(input wire signed [3:0] sa, sb, input wire [3:0] ua, output wire o);
  assign o = (sa + sb) < ua;
endmodule

// breadth: clean | A sum of a signed and an unsigned operand is already unsigned, so comparing it with an unsigned operand matches signedness.
// pair: arithmetic-operand-signedness
module top(input wire signed [3:0] sa, input wire [3:0] ua, ub, output wire o);
  assign o = (sa + ua) < ub;
endmodule

// breadth: reports | A sum of a signed and an unsigned operand becomes unsigned, so comparing it with a signed operand mixes signedness.
module top(input wire signed [3:0] sa, input wire [3:0] ua, output wire o);
  assign o = (sa + ua) < sa;
endmodule

// breadth: reports | A bitwise expression of signed operands is signed, so comparing it with an unsigned operand mixes signedness.
module top(input wire signed [3:0] sa, sb, input wire [3:0] ua, output wire o);
  assign o = (sa & sb) < ua;
endmodule

// breadth: reports | A reduction operator yields a 1-bit unsigned result even on a signed operand, so comparing it with a signed operand mixes signedness.
// pair: reduction-result-is-unsigned
module top(input wire signed [3:0] sa, output wire o);
  assign o = (&sa) < sa;
endmodule

// breadth: clean | A reduction result compared with an unsigned signal is unsigned on both sides.
// pair: reduction-result-is-unsigned
module top(input wire signed [3:0] sa, input wire u, output wire o);
  assign o = (&sa) < u;
endmodule

// breadth: reports | A comparison expression yields a 1-bit unsigned result, so comparing it with a signed operand mixes signedness.
module top(input wire signed [3:0] sa, sb, output wire o);
  assign o = (sa == sb) < sa;
endmodule

// breadth: reports | A conditional expression with one signed and one unsigned branch is unsigned, so comparing it with a signed operand mixes signedness.
// pair: ternary-branch-signedness
module top(input wire s, input wire signed [3:0] sa, input wire [3:0] ua, output wire o);
  assign o = (s ? sa : ua) < sa;
endmodule

// breadth: clean | A conditional expression whose branches are both signed remains signed.
// pair: ternary-branch-signedness
module top(input wire s, input wire signed [3:0] sa, sb, output wire o);
  assign o = (s ? sa : sb) < sa;
endmodule

// breadth: reports | A part-select of a signed vector is unsigned, so comparing it relationally with a signed operand mixes signedness.
// pair: part-select-sign
module top(input wire signed [7:0] sa, input wire signed [3:0] sb, output wire o);
  assign o = sa[3:0] < sb;
endmodule

// breadth: clean | A non-negative sized signed literal (4'sd1) has the same value signed or unsigned, so it is skipped like an unsized literal.
module top(input wire [3:0] ua, output wire o);
  assign o = ua < 4'sd1;
endmodule

// breadth: reports | A sized literal without `s` (`4'd5`) is unsigned, so the comparison is unsigned and a negative `sa` is read as a large value; its non-negative value does not make it signed.
// pair: based-literal-sign
module top(input wire signed [3:0] sa, output wire o);
  assign o = sa < 4'd5;
endmodule

// breadth: clean | The same literal against an unsigned operand: both sides are unsigned.
// pair: based-literal-sign
module top(input wire [3:0] ua, output wire o);
  assign o = ua < 4'd5;
endmodule

// breadth: reports | A binary literal without `s` is unsigned like a decimal based literal, so it makes the comparison with a signed operand unsigned.
module top(input wire signed [3:0] sa, output wire o);
  assign o = sa < 4'b0101;
endmodule

// breadth: reports | An unsigned based literal of a different width than the signed operand in an equality: the signed operand is zero-extended and its sign is lost.
// pair: based-literal-equality
module top(input wire signed [3:0] sa, output wire o);
  assign o = sa == 8'd5;
endmodule

// breadth: clean | The same equality at equal width compares identical bit patterns.
// pair: based-literal-equality
module top(input wire signed [3:0] sa, output wire o);
  assign o = sa == 4'd5;
endmodule

// breadth: reports | A negative signed sized literal against an unsigned operand mixes signedness: the literal is read as an unsigned value in the relational comparison.
// pair: negative-literal-form
module top(input wire [3:0] ua, output wire o);
  assign o = ua < -4'sd1;
endmodule

// breadth: clean | A part-select of a signed vector compared relationally with an unsigned operand is unsigned on both sides.
// pair: part-select-sign
module top(input wire signed [7:0] sa, input wire [3:0] ub, output wire o);
  assign o = sa[3:0] < ub;
endmodule

// breadth: reports | A name declared with a signed typedef is signed, so comparing it relationally with an unsigned vector mixes signedness.
// pair: typedef-sign
module top(input logic [3:0] u, output logic o);
  typedef logic signed [3:0] s_t;
  s_t a;
  assign a = 4'sd3;
  assign o = a < u;
endmodule

// breadth: clean | Two names declared with the same signed typedef compared relationally are signed on both sides.
// pair: typedef-sign
module top(output logic o);
  typedef logic signed [3:0] s_t;
  s_t a;
  s_t b;
  assign a = 4'sd3;
  assign b = 4'sd2;
  assign o = a < b;
endmodule

// breadth: reports | A function declared to return a signed value yields a signed result, so comparing the call relationally with an unsigned vector mixes signedness.
// pair: function-result-sign
module top(input logic [3:0] u, output logic o);
  function automatic logic signed [3:0] f(input logic [3:0] x);
    return x;
  endfunction
  assign o = f(u) < u;
endmodule

// breadth: clean | A call of the same function compared relationally with a signed operand is signed on both sides.
// pair: function-result-sign
module top(input logic [3:0] u, input logic signed [3:0] s, output logic o);
  function automatic logic signed [3:0] f(input logic [3:0] x);
    return x;
  endfunction
  assign o = f(u) < s;
endmodule

// breadth: reports | A cast to a signed type keeps the signed type, so comparing it relationally with an unsigned operand mixes signedness.
// pair: signed-cast-sign
module top(input logic [3:0] u, output logic o);
  assign o = signed'(u) < u;
endmodule

// breadth: clean | A signed cast of the other operand as well makes both operands signed.
// pair: signed-cast-sign
module top(input logic [3:0] u, output logic o);
  assign o = signed'(u) < signed'(u);
endmodule

// breadth: reports | A parameter written with a signed type that an instance overrides with a negative value: the instance compares it relationally with an unsigned vector, so signedness mixes (an override is converted to the declared type).
// pair: typed-parameter-sign
module leaf #(parameter int P = 3)(input wire [3:0] ua, output wire o);
  assign o = ua < P;
endmodule
module top(input wire [3:0] ua, output wire o);
  leaf #(.P(-1)) u (.ua(ua), .o(o));
endmodule

// breadth: clean | The same parameter written with an unsigned type is unsigned on both sides.
// pair: typed-parameter-sign
module top #(parameter int unsigned P = 3)(input wire [3:0] ua, output wire o);
  assign o = ua < P;
endmodule

// breadth: reports | A localparam with a negative value is fixed but does not read the same unsigned, so comparing it with an unsigned vector is reported.
// pair: negative-localparam
module top(input wire [3:0] ua, output wire o);
  localparam int N = -1;
  assign o = ua < N;
endmodule

// breadth: clean | A signed loop variable that starts at a non-negative constant and is only counted up is never negative, so comparing it with an unsigned parameter is not a mismatch.
// pair: loop-variable
module top #(parameter int unsigned N = 4)(output logic [3:0] y);
  always_comb begin
    y = '0;
    for (int j = 0; j < N; j++) y[j] = 1'b1;
  end
endmodule

// breadth: reports | The same loop variable written in the loop body can be negative, so the comparison is reported.
// pair: loop-variable
module top #(parameter int unsigned N = 4)(input logic [2:0] k, output logic [3:0] y);
  always_comb begin
    y = '0;
    for (int j = 0; j < N; j++) begin
      j = j - int'(k);
      y[0] = 1'b1;
    end
  end
endmodule

// breadth: clean | The same localparam with a non-negative value is not a mismatch.
// pair: negative-localparam
module top(input wire [3:0] ua, output wire o);
  localparam int N = 1;
  assign o = ua < N;
endmodule

// breadth: clean | A generate loop variable that starts at a non-negative constant and is only counted up is never negative, so its bound is not a mismatch (a genvar cannot be written in the loop body).
// pair: generate-loop-variable
module top #(parameter int unsigned N = 4)(output logic [3:0] y);
  for (genvar g = 0; g < N; g++) begin : gen
    assign y[g] = 1'b1;
  end
endmodule

// breadth: reports | The same kind of generate loop variable counted down is not exempt: its bound is compared as an unsigned value, and the genvar is signed.
// pair: generate-loop-variable
module top #(parameter int unsigned LOW = 0)(output logic [3:0] y);
  for (genvar g = 3; g >= LOW; g--) begin : gen
    assign y[g] = 1'b1;
  end
endmodule

// breadth: reports | A generate loop variable that starts at a negative constant can be negative, so its bound is reported.
// pair: generate-loop-start
module top #(parameter int unsigned N = 4)(output logic [3:0] y);
  for (genvar g = -1; g < N; g++) begin : gen
    if (g >= 0) begin : body
      assign y[g] = 1'b1;
    end
  end
endmodule

// breadth: clean | The same loop starting at zero is not a mismatch.
// pair: generate-loop-start
module top #(parameter int unsigned N = 4)(output logic [3:0] y);
  for (genvar g = 0; g < N; g++) begin : gen
    assign y[g] = 1'b1;
  end
endmodule

// breadth: reports | A signed parameter whose value in the instance is negative, compared relationally with an unsigned vector.
// pair: signed-constant-value
module top #(parameter int P = -1)(input wire [3:0] ua, output wire o);
  assign o = ua < P;
endmodule

// breadth: clean | The same parameter with a value in the instance that is not negative: it reads the same signed or unsigned (the compiler still reports it).
// pair: signed-constant-value
module top #(parameter int P = 3)(input wire [3:0] ua, output wire o);
  assign o = ua < P;
endmodule

// breadth: reports | A constant expression of parameters whose value in the instance is negative, compared relationally with an unsigned vector.
// pair: signed-constant-expression
module top #(parameter int W = 4)(input wire [3:0] ua, output wire o);
  assign o = ua < (W - 5);
endmodule

// breadth: clean | A constant expression of parameters whose value in the instance is not negative (a power of two, as a FIFO pointer limit is written).
// pair: signed-constant-expression
module top #(parameter int W = 4)(input wire [3:0] ua, output wire o);
  assign o = ua < 2**(W-1);
endmodule

// breadth: reports | An unsigned constant against a signed variable is still reported whatever its value: the variable is read as an unsigned value.
// pair: unsigned-constant-expression
module top #(parameter int unsigned W = 4)(input wire signed [3:0] sa, output wire o);
  assign o = sa < (W - 1);
endmodule

// breadth: clean | The same expression written signed (an int parameter) has a value that is not negative and no unsigned operand.
// pair: unsigned-constant-expression
module top #(parameter int W = 4)(input wire signed [3:0] sa, output wire o);
  assign o = sa < (W - 1);
endmodule

