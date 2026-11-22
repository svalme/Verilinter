// breadth: reports | A local variable of a function read before its write.
// pair: local-versus-module-variable
module top(output logic [3:0] o);
  function automatic logic [3:0] f(input logic [3:0] a);
    logic [3:0] t;
    f = t;
    t = a;
  endfunction
  assign o = f(4'd1);
endmodule

// breadth: clean | A module variable read in a function that a task writes: the order in the file says nothing, the call order decides.
// pair: local-versus-module-variable
module top(input logic clk);
  string decoded_str;
  logic [9:0] data_accessed;
  function automatic void dump(int fh);
    if ((data_accessed & 10'd1) != 0) $display("%s", decoded_str);
  endfunction
  task automatic decode_one(input string mnemonic);
    data_accessed = 10'd1;
    decoded_str = mnemonic;
  endtask
  always @(posedge clk) begin
    decode_one("add");
    dump(1);
  end
endmodule

// breadth: reports | A variable read before its blocking write in one combinational block.
module top(input logic a, output logic y);
  logic t;
  always_comb begin
    y = t;
    t = a;
  end
endmodule

// breadth: clean | A variable written before it is read in the same block.
module top(input logic a, output logic y);
  logic t;
  always_comb begin
    t = a;
    y = t;
  end
endmodule

// breadth: clean | The members of an interface that no module in the file uses are driven by whoever connects to it.
interface stream_intf (input logic clk_i);
  logic data;
  logic valid;
  logic ready;
  assert property (@(posedge clk_i) valid && !ready |=> $stable(data));
endinterface

// breadth: clean | A string written by $sformat is written, not read.
module top;
  string file_name;
  initial begin
    $sformat(file_name, "%s_%h.log", "a", 4);
    $display("%s", file_name);
  end
endmodule

// breadth: clean | A module variable written under a condition and read later inside a task body is not reported: the task keeps state between calls, so the order of the lines says nothing.
module top(input logic clk, input logic [1:0] cmd, output logic o);
  logic powered_up;
  task automatic step;
    if (cmd == 2'd1) powered_up = 1'b1;
    if (powered_up && cmd == 2'd2) o = 1'b1;
  endtask
  always @(posedge clk) step();
endmodule
