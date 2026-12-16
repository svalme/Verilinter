// breadth: reports | A casez label that names a parameter written with a wildcard digit has no integer value, so it is not compared with the other items.
// pair: wildcard-parameter-vs-plain-parameter
module top(input logic [3:0] sel, output logic y);
  localparam logic [3:0] WILD = 4'b1?0?;
  always_comb begin
    y = 1'b0;
    casez (sel)
      WILD: y = 1'b1;
      4'b0000: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: clean | A casez label that names a parameter with plain digits has an integer value and is compared.
// pair: wildcard-parameter-vs-plain-parameter
module top(input logic [3:0] sel, output logic y);
  localparam logic [3:0] PLAIN = 4'b1101;
  always_comb begin
    y = 1'b0;
    casez (sel)
      PLAIN: y = 1'b1;
      4'b0000: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: clean | A casez label written as a literal with a wildcard digit is read as a bit pattern, so its value is known.
// pair: named-wildcard-vs-literal-wildcard
module top(input logic [3:0] sel, output logic y);
  always_comb begin
    y = 1'b0;
    casez (sel)
      4'b1?0?: y = 1'b1;
      4'b0000: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: reports | The same wildcard value reached through a parameter is not a bit pattern the judgment can read.
// pair: named-wildcard-vs-literal-wildcard
module top(input logic [3:0] sel, output logic y);
  localparam logic [3:0] WILD = 4'b1?0?;
  always_comb begin
    y = 1'b0;
    casez (sel)
      WILD: y = 1'b1;
      4'b0000: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: reports | A plain case label that names a parameter with an x digit has no integer value either.
module top(input logic [3:0] sel, output logic y);
  localparam logic [3:0] UNKNOWN = 4'b10x1;
  always_comb begin
    y = 1'b0;
    case (sel)
      UNKNOWN: y = 1'b1;
      4'b0000: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: reports | An instance that overrides the parameter with a wildcard value makes the label unknown there, though the default is plain.
// pair: overridden-wildcard-vs-default-only
module child #(parameter logic [3:0] LABEL = 4'b0001) (input logic [3:0] sel, output logic y);
  always_comb begin
    y = 1'b0;
    casez (sel)
      LABEL: y = 1'b1;
      4'b0000: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule
module top(input logic [3:0] sel, output logic y);
  child #(.LABEL(4'b1?0?)) u1(.sel(sel), .y(y));
endmodule

// breadth: clean | The same module whose instance keeps the plain default has a known label in every instance.
// pair: overridden-wildcard-vs-default-only
module child #(parameter logic [3:0] LABEL = 4'b0001) (input logic [3:0] sel, output logic y);
  always_comb begin
    y = 1'b0;
    casez (sel)
      LABEL: y = 1'b1;
      4'b0000: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule
module top(input logic [3:0] sel, output logic y);
  child #(.LABEL(4'b0011)) u1(.sel(sel), .y(y));
endmodule

// breadth: clean | A label that reads a runtime signal is a condition, not a label with a value, so it is not reported.
module top(input logic [3:0] sel, input logic ready, output logic y);
  always_comb begin
    y = 1'b0;
    case (1'b1)
      ready: y = 1'b1;
      sel[0]: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: clean | A wildcard parameter used as a label in a generate branch that no instance elaborates is not reported.
// pair: elaborated-vs-dead-branch
module top #(parameter bit EN = 1'b0) (input logic [3:0] sel, output logic y);
  localparam logic [3:0] WILD = 4'b1?0?;
  if (EN) begin : g
    always_comb begin
      y = 1'b0;
      casez (sel)
        WILD: y = 1'b1;
        4'b0000: y = 1'b0;
        default: y = 1'b0;
      endcase
    end
  end else begin : h
    assign y = 1'b0;
  end
endmodule

// breadth: reports | The same wildcard label in a generate branch that the instance elaborates is reported.
// pair: elaborated-vs-dead-branch
module top #(parameter bit EN = 1'b1) (input logic [3:0] sel, output logic y);
  localparam logic [3:0] WILD = 4'b1?0?;
  if (EN) begin : g
    always_comb begin
      y = 1'b0;
      casez (sel)
        WILD: y = 1'b1;
        4'b0000: y = 1'b0;
        default: y = 1'b0;
      endcase
    end
  end else begin : h
    assign y = 1'b0;
  end
endmodule

// breadth: clean | A casez with one wildcard-parameter label and no other item has nothing to compare it with, so no comparison is lost.
// pair: one-label-vs-two-labels
module top(input logic [3:0] sel, output logic y);
  localparam logic [3:0] WILD = 4'b1?0?;
  always_comb begin
    y = 1'b0;
    casez (sel)
      WILD: y = 1'b1;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: reports | The same casez with a second label has an item to compare the wildcard label with, so the comparison is lost.
// pair: one-label-vs-two-labels
module top(input logic [3:0] sel, output logic y);
  localparam logic [3:0] WILD = 4'b1?0?;
  always_comb begin
    y = 1'b0;
    casez (sel)
      WILD: y = 1'b1;
      4'b0000: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule
