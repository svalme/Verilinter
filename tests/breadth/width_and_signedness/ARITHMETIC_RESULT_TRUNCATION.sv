// breadth: reports | An addition with an operand wider than the target has arithmetic capacity exceeding the target width.
module top(input wire [7:0] a, input wire [3:0] b, output wire [3:0] o);
  assign o = a + b;
endmodule

// breadth: clean | The carry out of a sum is outside this rule by definition: a target as wide as the widest operand has the capacity the rule counts (the opt-in carry rule covers the wrap).
module top(input wire [3:0] a, input wire [3:0] b, output wire [3:0] o);
  assign o = a + b;
endmodule

// breadth: clean | A target one bit wider than the operands holds the carry of a sum.
module top(input wire [3:0] a, b, output wire [4:0] o);
  assign o = a + b;
endmodule

// breadth: reports | A subtraction with an operand wider than the target exceeds the target width.
module top(input wire [7:0] a, input wire [3:0] b, output wire [3:0] o);
  assign o = a - b;
endmodule

// breadth: clean | The borrow out of a subtraction is outside this rule by definition: a target as wide as the widest operand has the capacity the rule counts.
module top(input wire [3:0] a, input wire [3:0] b, output wire [3:0] o);
  assign o = a - b;
endmodule

// breadth: reports | A multiplication requires the sum of its operand widths, so two 4-bit operands into a 7-bit target truncate the 8-bit product capacity.
// pair: mul-product-capacity
module top(input wire [3:0] a, input wire [3:0] b, output wire [6:0] o);
  assign o = a * b;
endmodule

// breadth: clean | A target as wide as the sum of the multiplier operand widths holds the full product.
// pair: mul-product-capacity
module top(input wire [3:0] a, input wire [3:0] b, output wire [7:0] o);
  assign o = a * b;
endmodule

// breadth: reports | Chained multiplications sum the widths of every factor on the spine.
// pair: chained-mul-capacity
module top(input wire [3:0] a, b, c, output wire [10:0] o);
  assign o = a * b * c;
endmodule

// breadth: clean | A target as wide as the sum of all three factor widths holds the chained product.
// pair: chained-mul-capacity
module top(input wire [3:0] a, b, c, output wire [11:0] o);
  assign o = a * b * c;
endmodule

// breadth: reports | An addition containing a nested multiplication takes the product's summed capacity.
// pair: nested-mul-in-add
module top(input wire [3:0] a, b, c, output wire [6:0] o);
  assign o = (a * b) + c;
endmodule

// breadth: clean | A target wide enough for the nested product capacity in an addition.
// pair: nested-mul-in-add
module top(input wire [3:0] a, b, c, output wire [7:0] o);
  assign o = (a * b) + c;
endmodule

// breadth: reports | A conditional expression with a multiplication branch whose product capacity exceeds both the simple branch width and the target width.
// pair: ternary-mul-branch
module top(input wire s, input wire [3:0] a, b, output wire [3:0] o);
  assign o = s ? (a * b) : a;
endmodule

// breadth: clean | The same conditional expression when the target is wide enough for the product branch.
// pair: ternary-mul-branch
module top(input wire s, input wire [3:0] a, b, output wire [7:0] o);
  assign o = s ? (a * b) : a;
endmodule

// breadth: clean | A plain signal wider than the target has a simple operand width equal to its natural width, so it is left to ASSIGNMENT_TRUNCATION.
// pair: arithmetic-versus-plain-transfer
module top(input wire [7:0] a, input wire [3:0] b, output wire [3:0] o);
  assign o = a;
endmodule

// breadth: reports | Combining that wide signal in an addition makes it a computed expression with no simple operand width, so this rule reports it.
// pair: arithmetic-versus-plain-transfer
module top(input wire [7:0] a, input wire [3:0] b, output wire [3:0] o);
  assign o = a + b;
endmodule

// breadth: reports | A signedness cast changes the signedness and leaves the width and the bits as they are, so a cast around a product does not give back the bits the product needs: the product is cut to the target width exactly as in the uncast form.
// pair: signedness-cast-around-product
module top(input wire [3:0] a, b, output wire [3:0] o);
  assign o = $signed(a * b);
endmodule

// breadth: clean | A cast to an explicit size is a boundary the author wrote: the product is computed at the stated width, so an 8-bit cast into an 8-bit target loses nothing.
// pair: signedness-cast-around-product
module top(input wire [3:0] a, b, output wire [7:0] o);
  assign o = 8'(a * b);
endmodule

// breadth: reports | The unsigned cast is the same: it changes the signedness only.
module top(input wire [3:0] a, b, output wire [3:0] o);
  assign o = $unsigned(a * b);
endmodule

// breadth: clean | A signedness cast around a product into a target that holds the full product loses nothing.
module top(input wire [3:0] a, b, output wire [7:0] o);
  assign o = $signed(a * b);
endmodule

// breadth: reports | Casting the individual factors before multiplying keeps the full-product capacity check.
module top(input wire [3:0] a, b, output wire [3:0] o);
  assign o = $signed(a) * $signed(b);
endmodule

// breadth: reports | A bitwise binary expression has no simple expression width and its natural width is the widest operand, which exceeds the target.
// pair: bitwise-operand-capacity
module top(input wire [7:0] a, input wire [3:0] b, output wire [3:0] o);
  assign o = a & b;
endmodule

// breadth: clean | A bitwise binary expression whose widest operand fits in the target.
// pair: bitwise-operand-capacity
module top(input wire [3:0] a, input wire [3:0] b, output wire [3:0] o);
  assign o = a & b;
endmodule

// breadth: reports | A bitwise negation takes its operand's width and is reported when that exceeds the target.
module top(input wire [7:0] a, output wire [3:0] o);
  assign o = ~a;
endmodule

// breadth: clean | A bitwise expression with a parameter operand has unknown natural width because the parameter's declared width does not bound its value.
module top(input wire [7:0] a, output wire [3:0] o);
  localparam int P = 3;
  assign o = a & P;
endmodule

// breadth: reports | An addition with a sized literal uses the literal's declared width.
module top(input wire [7:0] a, output wire [3:0] o);
  assign o = a + 8'd1;
endmodule

// breadth: reports | An addition with an unsized literal has no width of its own, but its variable operand is already wider than the target, so the sum loses bits whatever the literal is.
// pair: unsized-literal-operand
module top(input wire [7:0] a, output wire [3:0] o);
  assign o = a + 1;
endmodule

// breadth: clean | The same addition into a target wide enough for the variable operand and the carry: the unsized literal takes the target's width.
// pair: unsized-literal-operand
module top(input wire [3:0] a, output wire [7:0] o);
  assign o = a + 1;
endmodule

// breadth: reports | A subtraction with an unsized literal is reported for the same reason: the variable operand alone is wider than the target.
module top(input wire [7:0] a, output wire [3:0] o);
  assign o = a - 1;
endmodule

// breadth: reports | The unsized literal as the first operand changes nothing: the variable operand is still wider than the target.
module top(input wire [7:0] a, output wire [3:0] o);
  assign o = 1 + a;
endmodule

// breadth: reports | A product with an unsized literal: the variable operand's bits are a floor for the product, which is already wider than the target.
module top(input wire [7:0] a, output wire [3:0] o);
  assign o = a * 3;
endmodule

// breadth: reports | A chain of additions with unsized literals keeps the floor of the one variable operand.
module top(input wire [7:0] a, output wire [3:0] o);
  assign o = a + 1 + 2;
endmodule

// breadth: clean | An expression of unsized literals only has no operand with a width, so nothing is known to exceed the target.
module top(output wire [3:0] o);
  assign o = 1 + 2;
endmodule

// breadth: reports | A shift expression inside an addition contributes the shifted operand's width.
module top(input wire [7:0] a, input wire [3:0] b, output wire [3:0] o);
  assign o = (a << 1) + b;
endmodule

// breadth: reports | A concatenation inside an addition contributes the sum of its member widths.
module top(input wire [3:0] a, b, c, output wire [3:0] o);
  assign o = {a, b} + c;
endmodule

// breadth: reports | A declarator initializer is checked against the declared width.
module top(input wire [3:0] a, b);
  wire [3:0] o = a * b;
endmodule

// breadth: reports | A port default expression whose value does not fit the port is reported (4'd15 * 4'd15 is 225).
module top(input wire [3:0] a = 4'd15 * 4'd15, output wire [3:0] o);
  assign o = a;
endmodule

// breadth: reports | The rule judges the width capacity of the operands, not the value: 4'd2 * 4'd3 can fill 8 bits, so a 4-bit port is reported even though this product is 6.
// pair: constant-product
module top(input wire [3:0] a = 4'd2 * 4'd3, output wire [3:0] o);
  assign o = a;
endmodule

// breadth: clean | A port wide enough for the full capacity of 4'd2 * 4'd3 holds every bit the operands can fill.
// pair: constant-product
module top(input wire [7:0] a = 4'd2 * 4'd3, output wire [7:0] o);
  assign o = a;
endmodule

// breadth: reports | A nonblocking assignment is checked against its target width.
// pair: assignment-operator
module top(input logic clk, input logic [7:0] a, input logic [3:0] b, output logic [3:0] o);
  always_ff @(posedge clk) o <= a + b;
endmodule

// breadth: clean | A compound assignment is excluded because its right-hand side is an operand rather than the full assigned expression.
// pair: assignment-operator
module top(input logic clk, input logic [7:0] a, output logic [3:0] o);
  always_ff @(posedge clk) o += a;
endmodule

// breadth: reports | A part-select target is checked at the selected slice width rather than the base signal width.
module top(input wire [3:0] a, b, output wire [7:0] o);
  assign o[3:0] = a * b;
  assign o[7:4] = 4'd0;
endmodule

// breadth: reports | A concatenated target narrower than the arithmetic capacity is reported.
// pair: concatenated-target-width
module top(input wire [3:0] a, b, output wire [2:0] x, y);
  assign {x, y} = a * b;
endmodule

// breadth: clean | A concatenated target whose combined width matches the arithmetic capacity.
// pair: concatenated-target-width
module top(input wire [3:0] a, b, output wire [3:0] x, y);
  assign {x, y} = a * b;
endmodule

// breadth: reports | An unpacked array element used as an arithmetic operand contributes the element width.
module top(input wire [3:0] b, output wire [3:0] o);
  logic [7:0] mem [4];
  assign o = mem[0] + b;
endmodule

// breadth: reports | A variable declared with a typedef contributes the typedef's packed width in arithmetic.
module top(input wire [3:0] b, output wire [3:0] o);
  typedef logic [7:0] byte_t;
  byte_t a;
  assign o = a + b;
endmodule

// breadth: reports | A generate branch selected by default parameter values is checked.
// pair: generate-branch-selected
module top #(parameter W = 4)(input wire [W-1:0] a, b, output wire [3:0] o);
  if (W == 4) begin : g
    assign o = a * b;
  end
endmodule

// breadth: clean | A generate branch switched off by default parameter values is skipped.
// pair: generate-branch-selected
module top #(parameter W = 4)(input wire [W-1:0] a, b, output wire [3:0] o);
  if (W == 8) begin : g
    assign o = a * b;
  end
endmodule

// breadth: clean | Incrementing a counter wraps at its top value, which is a carry out of the sum and outside this rule by definition.
module top(input logic clk, output logic [3:0] c);
  always_ff @(posedge clk) c <= c + 1;
endmodule

// breadth: reports | A call has the return width of its function, so a sum with an 8-bit function result into a 4-bit target is reported.
// pair: function-result-width
module top(input wire x, input wire [3:0] b, output wire [3:0] o);
  function automatic [7:0] f(input y);
    f = 8'h1;
  endfunction
  assign o = f(x) + b;
endmodule

// breadth: reports | A packed struct member has its declared width, so a sum with an 8-bit field into a 4-bit target is reported.
// pair: struct-member-width
module top(input wire [3:0] b, output wire [3:0] o);
  struct packed { logic [7:0] x; } s;
  assign o = s.x + b;
endmodule

// breadth: clean | A sum with an 8-bit function result into an 8-bit target is not reported.
// pair: function-result-width
module top(input wire x, input wire [3:0] b, output wire [7:0] o);
  function automatic [7:0] f(input y);
    f = 8'h1;
  endfunction
  assign o = f(x) + b;
endmodule

// breadth: clean | A sum with an 8-bit struct field into an 8-bit target is not reported.
// pair: struct-member-width
module top(input wire [3:0] b, output wire [7:0] o);
  struct packed { logic [7:0] x; } s;
  assign o = s.x + b;
endmodule

// breadth: reports | A cast to 8 bits gives the operand that width, so a sum with it into a 4-bit target is reported.
// pair: cast-width
module top(input wire [3:0] b, output wire [3:0] o);
  assign o = 8'(b) + b;
endmodule

// breadth: clean | The same sum into an 8-bit target is not reported.
// pair: cast-width
module top(input wire [3:0] b, output wire [7:0] o);
  assign o = 8'(b) + b;
endmodule

// breadth: clean | A constant operand adds the bits of its value, not of its type: a 4-bit operand times the constant 2 needs at most 6 bits, which an 8-bit target holds, although the constant is declared 32 bits wide.
// pair: constant-operand-value
module top(input wire [3:0] a, output wire [7:0] y);
  localparam int unsigned N = 2;
  assign y = a * N;
endmodule

// breadth: reports | The same product with a constant of 200 needs 12 bits, which an 8-bit target does not hold.
// pair: constant-operand-value
module top(input wire [3:0] a, output wire [7:0] y);
  localparam int unsigned N = 200;
  assign y = a * N;
endmodule

// breadth: reports | The keyword cast `signed'(x)` changes the signedness only, like `$signed`, so a product inside it still needs its full capacity and loses bits in a 4-bit target.
// pair: keyword-signedness-cast-around-product
module top(input wire [3:0] a, b, output wire [3:0] o);
  assign o = signed'(a * b);
endmodule

// breadth: clean | The same keyword cast around a product into a target that holds the full product loses nothing.
// pair: keyword-signedness-cast-around-product
module top(input wire [3:0] a, b, output wire [7:0] o);
  assign o = signed'(a * b);
endmodule

// breadth: reports | The keyword cast `unsigned'(x)` is the same: it changes the signedness only.
module top(input wire [3:0] a, b, output wire [3:0] o);
  assign o = unsigned'(a * b);
endmodule

// breadth: reports | The if branch holding the product is the one the instance takes.
// pair: if-branch-reached
module leaf #(parameter bit EN = 1'b1)(input logic [7:0] a, input logic [7:0] b, output logic [7:0] y);
  always_comb begin
    y = 8'd0;
    if (EN) y = a * b;
  end
endmodule
module top(input logic [7:0] a, input logic [7:0] b, output logic [7:0] y);
  leaf #(.EN(1'b1)) u (.a(a), .b(b), .y(y));
endmodule

// breadth: clean | The if branch holding the product is one the instance never takes.
// pair: if-branch-reached
module leaf #(parameter bit EN = 1'b0)(input logic [7:0] a, input logic [7:0] b, output logic [7:0] y);
  always_comb begin
    y = 8'd0;
    if (EN) y = a * b;
  end
endmodule
module top(input logic [7:0] a, input logic [7:0] b, output logic [7:0] y);
  leaf #(.EN(1'b0)) u (.a(a), .b(b), .y(y));
endmodule

// breadth: reports | The arm of a conditional expression that the instance takes is a product wider than the target.
// pair: conditional-arm-taken
module leaf #(parameter bit KEEP = 1'b1)(input logic [7:0] a, input logic [7:0] b, input logic [7:0] n, output logic [7:0] y);
  assign y = KEEP ? a * b : n;
endmodule
module top(input logic [7:0] a, input logic [7:0] b, input logic [7:0] n, output logic [7:0] y);
  leaf #(.KEEP(1'b1)) u (.a(a), .b(b), .n(n), .y(y));
endmodule

// breadth: clean | The product is the arm the instance does not take: the arm it takes fits the target.
// pair: conditional-arm-taken
module leaf #(parameter bit KEEP = 1'b0)(input logic [7:0] a, input logic [7:0] b, input logic [7:0] n, output logic [7:0] y);
  assign y = KEEP ? a * b : n;
endmodule
module top(input logic [7:0] a, input logic [7:0] b, input logic [7:0] n, output logic [7:0] y);
  leaf #(.KEEP(1'b0)) u (.a(a), .b(b), .n(n), .y(y));
endmodule
