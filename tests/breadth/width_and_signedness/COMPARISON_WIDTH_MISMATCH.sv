// breadth: reports | Two operands whose declared widths differ are reported, in either direction.
// pair: operand-widths
module top(input wire [3:0] a, input wire [7:0] b, output wire o);
  assign o = a == b;
endmodule

// breadth: clean | Two operands of the same width.
// pair: operand-widths
module top(input wire [3:0] a, input wire [3:0] c, output wire o);
  assign o = a == c;
endmodule

// breadth: reports | Every comparison operator is checked, including the case-equality and wildcard forms.
// expect: 10
module top(input wire [3:0] a, input wire [7:0] b, output wire [9:0] o);
  assign o[0] = a == b;
  assign o[1] = a != b;
  assign o[2] = a < b;
  assign o[3] = a <= b;
  assign o[4] = a > b;
  assign o[5] = a >= b;
  assign o[6] = a === b;
  assign o[7] = a !== b;
  assign o[8] = a ==? b;
  assign o[9] = a !=? b;
endmodule

// breadth: reports | A comparison in a procedural condition is checked like one in a continuous assignment.
module top(input wire [3:0] a, input wire [7:0] b, output reg o);
  always @* begin
    if (a == b) o = 1'b1;
    else o = 1'b0;
  end
endmodule

// breadth: reports | A part-select wider than the other operand.
// pair: select-width
module top(input wire [7:0] b, input wire [3:0] a, output wire o);
  assign o = b[7:2] == a;
endmodule

// breadth: clean | A part-select exactly as wide as the other operand.
// pair: select-width
module top(input wire [7:0] b, input wire [3:0] a, output wire o);
  assign o = b[7:4] == a;
endmodule

// breadth: reports | A single bit compared with a vector.
// pair: bit-select-width
module top(input wire [3:0] a, output wire o);
  assign o = a[3] == a;
endmodule

// breadth: clean | A single bit compared with a one-bit signal.
// pair: bit-select-width
module top(input wire [3:0] a, input wire f, output wire o);
  assign o = a[3] == f;
endmodule

// breadth: reports | A concatenation wider than the other operand.
module top(input wire [3:0] a, input wire [3:0] c, output wire o);
  assign o = {a, c} == a;
endmodule

// breadth: clean | A concatenation exactly as wide as the other operand.
module top(input wire [3:0] a, input wire [3:0] c, input wire [7:0] b, output wire o);
  assign o = {a, c} == b;
endmodule

// breadth: reports | A replication wider than the other operand.
module top(input wire [3:0] a, output wire o);
  assign o = {2{a}} == a;
endmodule

// breadth: reports | A comparison result is one bit, so comparing it with a vector is a width difference.
// pair: comparison-result-width
module top(input wire [3:0] a, input wire [3:0] c, output wire o);
  assign o = (a == c) == a;
endmodule

// breadth: clean | A comparison result compared with a one-bit signal.
// pair: comparison-result-width
module top(input wire [3:0] a, input wire [3:0] c, input wire f, output wire o);
  assign o = (a == c) == f;
endmodule

// breadth: reports | A reduction result is one bit, so comparing it with a vector is a width difference.
// pair: reduction-width
module top(input wire [3:0] a, output wire o);
  assign o = (&a) == a;
endmodule

// breadth: clean | A reduction result compared with a one-bit signal.
// pair: reduction-width
module top(input wire [3:0] a, input wire f, output wire o);
  assign o = (&a) == f;
endmodule

// breadth: reports | A sum of narrow operands compared with a wider vector.
// pair: arithmetic-operand-width
module top(input wire [3:0] a, input wire [3:0] c, input wire [7:0] b, output wire o);
  assign o = (a + c) == b;
endmodule

// breadth: clean | A sum of narrow operands compared with a vector of the operands' own width.
// pair: arithmetic-operand-width
module top(input wire [3:0] a, input wire [3:0] c, output wire o);
  assign o = (a + c) == a;
endmodule

// breadth: clean | A sum with an unsized literal has no recoverable width, so the common `x == y + 1` check is not reported.
module top(input wire [3:0] a, input wire [3:0] c, output wire o);
  assign o = a == c + 1;
endmodule

// breadth: reports | A bitwise result takes its widest operand's width, which differs from the wider vector.
// pair: bitwise-operand-width
module top(input wire [3:0] a, input wire [3:0] c, input wire [7:0] b, output wire o);
  assign o = (a & c) == b;
endmodule

// breadth: clean | A bitwise result compared with a vector of the operands' own width.
// pair: bitwise-operand-width
module top(input wire [3:0] a, input wire [3:0] c, output wire o);
  assign o = (a & c) == a;
endmodule

// breadth: clean | A bitwise expression with a parameter operand is unknown, because the parameter's declared width does not limit its value.
module top(input wire [3:0] a, input wire [3:0] c, output wire o);
  localparam P = 3;
  assign o = (a & P) == c;
endmodule

// breadth: reports | A shifted operand keeps its own width, which differs from the wider vector.
// pair: shift-operand-width
module top(input wire [3:0] a, input wire [7:0] b, output wire o);
  assign o = (a << 1) == b;
endmodule

// breadth: clean | A shifted operand compared with a vector of its own width.
// pair: shift-operand-width
module top(input wire [3:0] a, input wire [3:0] c, output wire o);
  assign o = (a << 1) == c;
endmodule

// breadth: reports | A conditional expression takes its widest branch's width.
module top(input wire f, input wire [3:0] a, input wire [3:0] c, input wire [7:0] b, output wire o);
  assign o = (f ? a : c) == b;
endmodule

// breadth: reports | An element of an unpacked array compared with a narrower vector.
module top(input wire [3:0] a, output wire o);
  logic [7:0] mem [4];
  assign o = mem[0] == a;
endmodule

// breadth: reports | A name declared with a plain typedef has the typedef's width.
module top(input wire [3:0] a, output wire o);
  typedef logic [7:0] byte_t;
  byte_t t;
  assign o = t == a;
endmodule

// breadth: clean | An enum member compared with a variable of the enum type: the width of a named type is not read.
module top(input wire f, output wire o);
  typedef enum logic [1:0] {IDLE, RUN} st_t;
  st_t st;
  assign o = st == IDLE;
endmodule

// breadth: reports | A 32-bit integer variable compared with a narrower counter; widening is accurate by the rule's definition though often intended.
module top(input wire [3:0] a, output wire o);
  integer k;
  assign o = a == k;
endmodule

// breadth: reports | An unsigned operand compared with a literal above its largest value, which can never be equal.
// pair: unsigned-literal-range
module top(input wire [3:0] a, output wire o);
  assign o = a == 16;
endmodule

// breadth: clean | The largest value an unsigned operand can hold.
// pair: unsigned-literal-range
module top(input wire [3:0] a, output wire o);
  assign o = a == 15;
endmodule

// breadth: reports | An ordering comparison against a literal above the largest value is always false.
module top(input wire [3:0] a, output wire o);
  assign o = a > 16;
endmodule

// breadth: clean | An unsized literal that fits the other operand's range is not a width mismatch.
module top(input wire [3:0] a, output wire o, p);
  assign o = a == 0;
  assign p = a >= 0;
endmodule

// breadth: reports | A negative literal compared with an unsigned operand can never be equal.
// pair: negative-literal-signedness
module top(input wire [3:0] a, output wire o);
  assign o = a == -1;
endmodule

// breadth: clean | A negative literal compared with a signed operand that can hold it.
// pair: negative-literal-signedness
module top(input wire signed [3:0] sa, output wire o);
  assign o = sa == -1;
endmodule

// breadth: reports | A signed operand compared with a literal above its largest value.
// pair: signed-literal-range
module top(input wire signed [3:0] sa, output wire o);
  assign o = sa == 8;
endmodule

// breadth: clean | The largest value a signed operand can hold.
// pair: signed-literal-range
module top(input wire signed [3:0] sa, output wire o);
  assign o = sa == 7;
endmodule

// breadth: reports | A signed operand compared with a literal below its smallest value.
module top(input wire signed [3:0] sa, output wire o);
  assign o = sa == -9;
endmodule

// breadth: reports | The literal may be on the left: it is checked against the other operand's range the same way.
// pair: literal-side
module top(input wire [3:0] a, output wire o);
  assign o = 16 == a;
endmodule

// breadth: clean | An in-range literal on the left.
// pair: literal-side
module top(input wire [3:0] a, output wire o);
  assign o = 0 == a;
endmodule

// breadth: reports | A sized literal wider than the other operand.
// pair: sized-literal-width
module top(input wire [3:0] a, output wire o);
  assign o = a == 5'd0;
endmodule

// breadth: clean | A sized literal of the other operand's width.
// pair: sized-literal-width
module top(input wire [3:0] a, output wire o);
  assign o = a == 4'd0;
endmodule

// breadth: reports | A parameter with a type has the type's width, here 32 bits.
// pair: parameter-typing
module top(input wire [3:0] a, output wire o);
  localparam int P = 3;
  assign o = a == P;
endmodule

// breadth: clean | A parameter with no type or range has the width of its value, which is not known here.
// pair: parameter-typing
module top(input wire [3:0] a, output wire o);
  localparam P = 3;
  assign o = a == P;
endmodule

// breadth: reports | A parameter with a range keeps that range, which is wider than the other operand.
// pair: parameter-range
module top(input wire [3:0] a, output wire o);
  localparam [7:0] P = 3;
  assign o = a == P;
endmodule

// breadth: clean | A parameter with a range as wide as the other operand.
// pair: parameter-range
module top(input wire [3:0] a, output wire o);
  localparam [3:0] P = 3;
  assign o = a == P;
endmodule

// breadth: reports | A vector whose width comes from a parameter default is compared at that width.
// pair: parameter-width-vector
module top #(parameter W = 8)(input wire [W-1:0] x, input wire [3:0] a, output wire o);
  assign o = x == a;
endmodule

// breadth: clean | The same comparison when the parameter default makes the widths equal.
// pair: parameter-width-vector
module top #(parameter W = 4)(input wire [W-1:0] x, input wire [3:0] a, output wire o);
  assign o = x == a;
endmodule

// breadth: reports | A generate branch that the default parameter values select is checked.
// pair: generate-branch-selected
module top #(parameter W = 4)(input wire [W-1:0] x, input wire [7:0] b, output wire o);
  if (W == 4) begin : g
    assign o = x == b;
  end
endmodule

// breadth: clean | A generate branch that the default parameter values switch off is not checked.
// pair: generate-branch-selected
module top #(parameter W = 4)(input wire [W-1:0] x, input wire [7:0] b, output wire o);
  if (W == 1) begin : g
    assign o = x == b;
  end
endmodule

// breadth: reports | The return width of a function call is the width slang gives it, so a result wider than the other operand is reported.
// pair: function-call-width
module top(input wire f, input wire [3:0] a, output wire o);
  function automatic [7:0] f1(input y);
    f1 = 8'h1;
  endfunction
  assign o = f1(f) == a;
endmodule

// breadth: clean | A function result of the same width as the other operand is not reported.
// pair: function-call-width
module top(input wire f, input wire [7:0] a, output wire o);
  function automatic [7:0] f1(input y);
    f1 = 8'h1;
  endfunction
  assign o = f1(f) == a;
endmodule

// breadth: reports | A packed struct member wider than the other operand is reported.
// pair: packed-struct-member-width
module top(input wire [3:0] a, output wire o);
  struct packed { logic [7:0] x; } s;
  assign o = s.x == a;
endmodule

// breadth: clean | A packed struct member of the same width as the other operand is not reported.
// pair: packed-struct-member-width
module top(input wire [7:0] a, output wire o);
  struct packed { logic [7:0] x; } s;
  assign o = s.x == a;
endmodule

// breadth: reports | An enum member takes the width of the enum's base type, so a member of a 4-bit enum compared with an 8-bit signal is reported.
// pair: enum-member-width
module top(input logic [7:0] a, output logic o);
  typedef enum logic [3:0] {E0, E1} e_t;
  assign o = a == E1;
endmodule

// breadth: clean | An enum member compared with a signal of the enum's base width is not reported.
// pair: enum-member-width
module top(input logic [3:0] a, output logic o);
  typedef enum logic [3:0] {E0, E1} e_t;
  assign o = a == E1;
endmodule

// breadth: reports | An enum written with no base type has the base type `int`, so its member is 32 bits and is reported against an 8-bit signal.
// pair: default-enum-member-width
module top(input logic [7:0] a, output logic o);
  typedef enum {D0, D1} d_t;
  assign o = a == D1;
endmodule

// breadth: clean | A member of an enum with no base type compared with a 32-bit signal is not reported.
// pair: default-enum-member-width
module top(input int unsigned a, output logic o);
  typedef enum {D0, D1} d_t;
  assign o = a == D1;
endmodule

// breadth: reports | A localparam declared with a width is sized by it, so a 4-bit localparam compared with an 8-bit signal is reported.
// pair: localparam-declared-width
module top(input logic [7:0] a, output logic o);
  localparam logic [3:0] LIMIT = 4'd3;
  assign o = a == LIMIT;
endmodule

// breadth: clean | A localparam declared with a width compared with a signal of that width is not reported.
// pair: localparam-declared-width
module top(input logic [3:0] a, output logic o);
  localparam logic [3:0] LIMIT = 4'd3;
  assign o = a == LIMIT;
endmodule

// breadth: clean | A parameter with no type and no range takes its width from its value, which is no width the author declared, so it is not sized against a signal.
// pair: untyped-parameter-declared-width
module top #(parameter LIMIT = 5)(input logic [7:0] a, output logic o);
  assign o = a == LIMIT;
endmodule

// breadth: reports | The same parameter written with a range is sized by it.
// pair: untyped-parameter-declared-width
module top #(parameter [3:0] LIMIT = 5)(input logic [7:0] a, output logic o);
  assign o = a == LIMIT;
endmodule

// breadth: reports | A cast to a width gives the expression that width, so a 16-bit cast compared with an 8-bit signal is reported.
// pair: cast-width
module top(input logic [7:0] a, input logic [3:0] b, output logic o);
  assign o = a == 16'(b);
endmodule

// breadth: clean | A cast to the other operand's width is not reported.
// pair: cast-width
module top(input logic [7:0] a, input logic [3:0] b, output logic o);
  assign o = a == 8'(b);
endmodule

// breadth: reports | A package constant is sized by its declared width, so a 12-bit package constant compared with an 8-bit signal is reported.
// pair: package-constant-width
package pk;
  localparam logic [11:0] WIDE = 12'd5;
endpackage
module top(input logic [7:0] a, output logic o);
  assign o = a == pk::WIDE;
endmodule

// breadth: clean | A package constant compared with a signal of its declared width is not reported.
// pair: package-constant-width
package pk;
  localparam logic [11:0] WIDE = 12'd5;
endpackage
module top(input logic [11:0] a, output logic o);
  assign o = a == pk::WIDE;
endmodule

// breadth: reports | The operands of a comparison have equal widths at the parameter's default and different widths in an instance that overrides it.
// pair: instance-width-decides
module child #(parameter N = 4)(input wire [N-1:0] a, input wire [3:0] b, output wire o);
  assign o = (a == b);
endmodule
module top(input wire [7:0] a, input wire [3:0] b, output wire o);
  child #(.N(8)) u (.a(a), .b(b), .o(o));
endmodule

// breadth: clean | The operands differ in width at the parameter's default and are equal in the only instance that overrides it.
// pair: instance-width-decides
module child #(parameter N = 8)(input wire [N-1:0] a, input wire [3:0] b, output wire o);
  assign o = (a == b);
endmodule
module top(input wire [3:0] a, input wire [3:0] b, output wire o);
  child #(.N(4)) u (.a(a), .b(b), .o(o));
endmodule

// breadth: reports | A comparison written in the condition of a generate `if` is judged like one in an `assign`: a 4-bit parameter against an 8-bit literal differs in width.
// pair: generate-condition
module top #(parameter logic [3:0] P = 4'd1)(output logic y);
  if (P == 8'd3) begin : gen
    assign y = 1'b1;
  end else begin : alt
    assign y = 1'b0;
  end
endmodule

// breadth: clean | The same generate condition with equal widths is not a mismatch.
// pair: generate-condition
module top #(parameter logic [3:0] P = 4'd1)(output logic y);
  if (P == 4'd3) begin : gen
    assign y = 1'b1;
  end else begin : alt
    assign y = 1'b0;
  end
endmodule

// breadth: reports | A system call compared with a narrower parameter in a generate condition is a mismatch.
// pair: generate-condition-call
module top #(parameter logic [3:0] P = 4'd3, parameter int N = 4)(output logic y);
  if (P == $clog2(N)) begin : gen
    assign y = 1'b1;
  end else begin : alt
    assign y = 1'b0;
  end
endmodule

// breadth: clean | A system call compared with an operand of the same width in a generate condition is not a mismatch.
// pair: generate-condition-call
module top #(parameter int P = 2, parameter int N = 4)(output logic y);
  if (P == $clog2(N)) begin : gen
    assign y = 1'b1;
  end else begin : alt
    assign y = 1'b0;
  end
endmodule
