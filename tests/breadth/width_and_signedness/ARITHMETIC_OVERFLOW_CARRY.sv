// breadth: reports | A sum into a target as wide as its operands loses the carry when the operands are large (15 + 1 gives 0).
// pair: carry-target-width
module top(input wire [3:0] a, input wire [3:0] b, output wire [3:0] o);
  assign o = a + b;
endmodule

// breadth: clean | A target one bit wider than the operands holds the carry of a sum.
// pair: carry-target-width
module top(input wire [3:0] a, input wire [3:0] b, output wire [4:0] o);
  assign o = a + b;
endmodule

// breadth: reports | A counter increment wraps at its top value: the unsized literal adds one to the largest value of the operand.
// pair: carry-counter
module top(input wire clk, output reg [3:0] c);
  always @(posedge clk) c <= c + 1;
endmodule

// breadth: clean | Adding zero cannot carry: the term is a constant and the range of the sum stays inside the target.
// pair: carry-counter
module top(input wire clk, output reg [3:0] c);
  always @(posedge clk) c <= c + 0;
endmodule

// breadth: reports | A compound `+=` is the sum of the target and the right side, so it wraps like `c <= c + 1`.
// pair: carry-compound
module top(input wire clk, output reg [3:0] c);
  always @(posedge clk) c += 1;
endmodule

// breadth: clean | A compound assignment that is not a sum (`|=`) has no carry.
// pair: carry-compound
module top(input wire clk, output reg [3:0] c);
  always @(posedge clk) c |= 1;
endmodule

// breadth: reports | Three terms of 4 bits can sum to 45, which needs 6 bits: a 5-bit target still loses a carry.
// pair: carry-term-count
module top(input wire [3:0] a, input wire [3:0] b, input wire [3:0] c, output wire [4:0] o);
  assign o = a + b + c;
endmodule

// breadth: clean | The same three terms into a 6-bit target hold every sum.
// pair: carry-term-count
module top(input wire [3:0] a, input wire [3:0] b, input wire [3:0] c, output wire [5:0] o);
  assign o = a + b + c;
endmodule

// breadth: clean | A target narrower than the operands is truncation, which `ARITHMETIC_RESULT_TRUNCATION` owns: this rule does not report the same site.
// pair: carry-owned-by-truncation
module top(input wire [7:0] a, input wire [7:0] b, output wire [3:0] o);
  assign o = a + b;
endmodule

// breadth: reports | The same operands into a target as wide as the operands: nothing is truncated, so only the carry is lost.
// pair: carry-owned-by-truncation
module top(input wire [7:0] a, input wire [7:0] b, output wire [7:0] o);
  assign o = a + b;
endmodule

// breadth: clean | The carry of a sum is written into a concatenation target, so it is kept.
// pair: carry-concatenation-target
module top(input wire [3:0] a, input wire [3:0] b, output wire carry, output wire [3:0] sum);
  assign {carry, sum} = a + b;
endmodule

// breadth: reports | The same sum into a target that is only the sum bits loses the carry.
// pair: carry-concatenation-target
module top(input wire [3:0] a, input wire [3:0] b, output wire [3:0] sum);
  assign sum = a + b;
endmodule

// breadth: reports | A parameter sets the operand width: in an instance where it is 4 the sum into 4 bits loses the carry.
// pair: carry-parameter-width
module top #(parameter W = 4)(input wire [W-1:0] a, input wire [W-1:0] b, output wire [W-1:0] o);
  assign o = a + b;
endmodule

// breadth: clean | The same sum into a target one bit wider than the parameter-sized operands keeps the carry in every instance.
// pair: carry-parameter-width
module top #(parameter W = 4)(input wire [W-1:0] a, input wire [W-1:0] b, output wire [W:0] o);
  assign o = a + b;
endmodule

// breadth: reports | A signed sum can leave the range of its target in either direction: -8 + -8 does not fit 4 signed bits.
// pair: carry-signed
module top(input wire signed [3:0] a, input wire signed [3:0] b, output wire signed [3:0] o);
  assign o = a + b;
endmodule

// breadth: clean | A signed sum into a target one bit wider holds every sum.
// pair: carry-signed
module top(input wire signed [3:0] a, input wire signed [3:0] b, output wire signed [4:0] o);
  assign o = a + b;
endmodule

// breadth: reports | A sum in the arm of a conditional is judged as its own chain: the arm that adds can carry.
// pair: carry-conditional-arm
module top(input wire sel, input wire [3:0] a, input wire [3:0] b, output wire [3:0] o);
  assign o = sel ? a + b : a;
endmodule

// breadth: clean | The same conditional whose sum arm is not taken in the instance (a constant condition) has no carry to report.
// pair: carry-conditional-arm
module top(input wire [3:0] a, input wire [3:0] b, output wire [3:0] o);
  assign o = 1'b0 ? a + b : a;
endmodule

// breadth: reports | The step of an ordinary loop variable in a procedural loop is a sum into a target as wide as its operands, like any other.
// pair: carry-genvar-step
module top(input wire clk, output reg [3:0] c);
  integer i;
  always @(posedge clk) begin
    for (i = 0; i < 4; i = i + 1) c <= c;
  end
endmodule

// breadth: clean | The step of a genvar is a value of elaboration: it counts the copies of a generate loop and is never a value of the running design, so it cannot wrap.
// pair: carry-genvar-step
module top(input wire clk, output reg [3:0] c);
  genvar g;
  generate
    for (g = 0; g < 4; g = g + 1) begin : gen
    end
  endgenerate
endmodule
